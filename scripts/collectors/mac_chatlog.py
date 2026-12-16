#!/usr/bin/env python3
"""macOS WeChat collector built around local chatlog decrypted databases.

100% local & offline:
- Detects installed macOS WeChat version, running state, chatlog binary, and accounts
  in ~/.chatlog/chatlog.json (never exposes or logs data_key).
- Optionally triggers `chatlog decrypt` to sync the latest decrypted SQLite DBs.
- Exports messages for a chosen year or date range into standard WeChat Insight JSONL.
- Extracts local WeChat Avatar/*.jpg images into avatars.json as pure offline base64.
"""

import argparse
import base64
import datetime
import glob
import hashlib
import json
import os
import plistlib
import re
import shutil
import sqlite3
import subprocess
import sys


DEFAULT_CHATLOG_CONFIG = os.path.expanduser("~/.chatlog/chatlog.json")
DEFAULT_OUT_DIR = os.path.expanduser("~/.wechat-insight/data")
WECHAT_APP_PLIST = "/Applications/WeChat.app/Contents/Info.plist"

MSG_TYPE_MAP = {
    1: "text",
    3: "image",
    34: "voice",
    42: "card",
    43: "video",
    47: "emoji",
    48: "location",
    49: "link",
    50: "voip",
    10000: "system",
    10002: "revoke",
}

APP_SUBTYPE_LABELS = {
    5: "link",
    6: "file",
    17: "live_location",
    19: "chat_forward",
    33: "miniprogram",
    36: "miniprogram",
    51: "channels",
    57: "quote",
    2000: "transfer",
    2001: "redpacket",
}

TITLE_RE = re.compile(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", re.DOTALL)
APP_TYPE_RE = re.compile(r"<type>(\d+)</type>")


def _md5_hex(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def find_chatlog_binary():
    candidates = [
        shutil.which("chatlog"),
        os.path.expanduser("~/go/bin/chatlog"),
        "/opt/homebrew/bin/chatlog",
        "/usr/local/bin/chatlog",
    ]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def detect_wechat_mac_app():
    info = {"installed": False, "version": None, "running": False}
    if os.path.isfile(WECHAT_APP_PLIST):
        info["installed"] = True
        try:
            with open(WECHAT_APP_PLIST, "rb") as f:
                pl = plistlib.load(f)
            info["version"] = str(pl.get("CFBundleShortVersionString") or pl.get("CFBundleVersion") or "")
        except Exception:
            pass
    try:
        res = subprocess.run(["pgrep", "-x", "WeChat"], capture_output=True, text=True, timeout=2)
        info["running"] = (res.returncode == 0 and bool(res.stdout.strip()))
    except Exception:
        pass
    return info


def _scan_db_years(work_dir: str):
    """Fast scan of available calendar years across decrypted Message/msg_*.db files."""
    if not work_dir or not os.path.isdir(work_dir):
        return []
    msg_dbs = sorted(glob.glob(os.path.join(work_dir, "Message", "msg_*.db")))
    min_ts = None
    max_ts = None
    for db_path in msg_dbs:
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            tables = [
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Chat_%'")
                if not r[0].endswith("_dels")
            ]
            for tbl in tables:
                cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{tbl}")')}
                if "msgCreateTime" not in cols:
                    continue
                row = conn.execute(
                    f'SELECT MIN(msgCreateTime), MAX(msgCreateTime) FROM "{tbl}" WHERE msgCreateTime > 1262304000'
                ).fetchone()
                if row and row[0]:
                    min_ts = row[0] if min_ts is None else min(min_ts, row[0])
                if row and row[1]:
                    max_ts = row[1] if max_ts is None else max(max_ts, row[1])
            conn.close()
        except Exception:
            continue
    if min_ts is None or max_ts is None:
        return []
    y0 = datetime.datetime.fromtimestamp(int(min_ts)).year
    y1 = datetime.datetime.fromtimestamp(int(max_ts)).year
    return list(range(y1, max(y0 - 1, 2010), -1))


def _parse_pb_fields(buf: bytes):
    """Minimal pure-Python protobuf wire parser for WeChat macOS topinfo.data."""
    i, n = 0, len(buf)
    fields = []
    while i < n:
        shift = 0
        key = 0
        while i < n:
            b = buf[i]
            i += 1
            key |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        fnum = key >> 3
        wtype = key & 7
        if wtype == 0:
            shift = 0
            val = 0
            while i < n:
                b = buf[i]
                i += 1
                val |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            fields.append((fnum, 0, val))
        elif wtype == 2:
            shift = 0
            ln = 0
            while i < n:
                b = buf[i]
                i += 1
                ln |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
            if i + ln > n:
                break
            fields.append((fnum, 2, buf[i : i + ln]))
            i += ln
        elif wtype == 5:
            i += 4
        elif wtype == 1:
            i += 8
        else:
            break
    return fields


def _resolve_account_identity(account_id: str, data_dir: str, work_dir: str):
    """Resolve human-readable nickname, masked wxid, and local avatar for a macOS WeChat account."""
    acc_hash = os.path.basename(data_dir.rstrip("/")) if data_dir else account_id
    if len(acc_hash) != 32 and len(account_id) == 32:
        acc_hash = account_id

    avatar = None
    if data_dir:
        av_dir = os.path.join(data_dir, "Avatar")
        avatar = _load_local_avatar_b64(av_dir, acc_hash)

    nickname = None
    wxid = None

    # 1. Check macOS WeChat topinfo.data (plaintext protobuf in parent version dir)
    if data_dir:
        topinfo = os.path.join(os.path.dirname(data_dir.rstrip("/")), "topinfo.data")
        if os.path.isfile(topinfo):
            try:
                raw = open(topinfo, "rb").read()
                fields = _parse_pb_fields(raw)
                cand_wxid = None
                cand_nick = None
                for fnum, wt, val in fields:
                    if wt != 2:
                        continue
                    try:
                        s = val.decode("utf-8").strip()
                    except UnicodeDecodeError:
                        continue
                    if not s:
                        continue
                    if fnum in (1, 2) and _md5_hex(s) == acc_hash:
                        cand_wxid = s
                    elif fnum == 5 and all(ord(c) >= 32 for c in s) and len(s) <= 40:
                        cand_nick = s
                if cand_wxid:
                    wxid = cand_wxid
                    if cand_nick:
                        nickname = cand_nick
            except Exception:
                pass

    # 2. Fallback: find self wxid & most common group DisplayName in decrypted group_new.db
    if (not nickname or not wxid) and work_dir:
        gdb = os.path.join(work_dir, "Group", "group_new.db")
        if os.path.isfile(gdb):
            try:
                conn = sqlite3.connect(f"file:{gdb}?mode=ro", uri=True)
                try:
                    if not wxid:
                        for (mems,) in conn.execute("SELECT m_nsChatRoomMemList FROM GroupContact LIMIT 80"):
                            for m in (mems or "").split(";"):
                                if m and _md5_hex(m) == acc_hash:
                                    wxid = m
                                    break
                            if wxid:
                                break
                    if wxid and not nickname:
                        from collections import Counter
                        names = Counter()
                        pat = re.compile(rf'<Member UserName="{re.escape(wxid)}"[^>]*>.*?</Member>', re.S)
                        dpat = re.compile(r"<DisplayName>(?:<!\[CDATA\[)?([^<\]]+)(?:\]\]>)?</DisplayName>")
                        for (packed,) in conn.execute("SELECT _packed_WCContactData FROM GroupContact LIMIT 80"):
                            if not packed:
                                continue
                            txt = packed.decode("utf-8", errors="ignore") if isinstance(packed, bytes) else str(packed)
                            for m in pat.finditer(txt):
                                dm = dpat.search(m.group(0))
                                if dm and dm.group(1).strip():
                                    names[dm.group(1).strip()] += 1
                        if names:
                            nickname = names.most_common(1)[0][0]
                finally:
                    conn.close()
            except Exception:
                pass

    if wxid and len(wxid) > 10:
        wxid_masked = f"{wxid[:8]}…{wxid[-3:]}"
    elif wxid:
        wxid_masked = wxid
    elif len(account_id) > 12:
        wxid_masked = f"{account_id[:6]}…{account_id[-4:]}"
    else:
        wxid_masked = account_id

    display_name = nickname or (f"微信账号 ({wxid_masked})" if wxid_masked else "本机微信账号")
    return {
        "display_name": display_name,
        "wxid_masked": wxid_masked,
        "avatar": avatar,
    }


def detect_environment(chatlog_config_path=DEFAULT_CHATLOG_CONFIG):
    """Inspect macOS WeChat + chatlog environment without exposing secrets."""
    wechat = detect_wechat_mac_app()
    chatlog_bin = find_chatlog_binary()
    config_path = os.path.expanduser(chatlog_config_path)
    accounts = []
    last_account = None

    if os.path.isfile(config_path):
        try:
            with open(config_path, encoding="utf-8") as f:
                cfg = json.load(f)
            last_account = cfg.get("last_account")
            for item in cfg.get("history") or []:
                if not isinstance(item, dict):
                    continue
                acc_id = str(item.get("account") or "")
                work_dir = os.path.expanduser(str(item.get("work_dir") or ""))
                data_dir = os.path.expanduser(str(item.get("data_dir") or ""))
                msg_dbs = sorted(glob.glob(os.path.join(work_dir, "Message", "msg_*.db"))) if work_dir else []
                years = _scan_db_years(work_dir) if msg_dbs else []
                ident = _resolve_account_identity(acc_id, data_dir, work_dir)
                accounts.append({
                    "account": acc_id,
                    "display_name": ident["display_name"],
                    "wxid_masked": ident["wxid_masked"],
                    "avatar": ident["avatar"],
                    "platform": str(item.get("platform") or ""),
                    "version": item.get("version"),
                    "full_version": str(item.get("full_version") or ""),
                    "work_dir": work_dir,
                    "data_dir": data_dir,
                    "has_key": bool(item.get("data_key")),
                    "has_decrypted_db": len(msg_dbs) > 0,
                    "db_count": len(msg_dbs),
                    "years": years,
                    "is_default": (acc_id == str(last_account or "")),
                })
        except Exception:
            pass

    existing_exports = []
    if os.path.isdir(DEFAULT_OUT_DIR):
        for p in sorted(glob.glob(os.path.join(DEFAULT_OUT_DIR, "messages_*.jsonl")), reverse=True):
            try:
                st = os.stat(p)
                existing_exports.append({
                    "path": p,
                    "name": os.path.basename(p),
                    "size_mb": round(st.st_size / (1024 * 1024), 2),
                    "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                })
            except OSError:
                pass

    return {
        "platform": sys.platform,
        "wechat": wechat,
        "chatlog_bin": chatlog_bin,
        "chatlog_installed": bool(chatlog_bin),
        "chatlog_config_exists": os.path.isfile(config_path),
        "accounts": accounts,
        "last_account": last_account,
        "existing_exports": existing_exports[:8],
    }


def _find_account_record(account=None, chatlog_config_path=DEFAULT_CHATLOG_CONFIG):
    config_path = os.path.expanduser(chatlog_config_path)
    if not os.path.isfile(config_path):
        return None
    with open(config_path, encoding="utf-8") as f:
        cfg = json.load(f)
    history = cfg.get("history") or []
    target = account or cfg.get("last_account")
    for item in history:
        if target and str(item.get("account")) == str(target):
            return item
    return history[0] if history else None


def run_chatlog_decrypt(account_record, chatlog_bin=None, on_progress=None):
    """Run `chatlog decrypt` locally using saved config (no secret printed)."""
    chatlog_bin = chatlog_bin or find_chatlog_binary()
    if not chatlog_bin:
        raise RuntimeError("未检测到 chatlog 命令，请先安装 chatlog 或使用「拖拽导入」方式。")
    data_dir = os.path.expanduser(str(account_record.get("data_dir") or ""))
    work_dir = os.path.expanduser(str(account_record.get("work_dir") or ""))
    data_key = str(account_record.get("data_key") or "")
    platform = str(account_record.get("platform") or "darwin")
    version = str(account_record.get("version") or "3")
    if not (data_dir and work_dir and data_key):
        raise RuntimeError("chatlog 账号配置不完整（缺少目录或密钥），请先完成一次 chatlog 初始化。")

    os.makedirs(work_dir, exist_ok=True)
    if on_progress:
        on_progress(12, "正在增量解密微信本地数据库…")
    cmd = [
        chatlog_bin,
        "decrypt",
        "-d", data_dir,
        "-w", work_dir,
        "-k", data_key,
        "-p", platform,
        "-v", version,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        err = (res.stderr or res.stdout or "").strip()
        # Redact any accidental key echo
        if data_key and data_key in err:
            err = err.replace(data_key, "***")
        raise RuntimeError(f"chatlog 解密失败：{err[:220] or '未知错误'}")
    return work_dir


def _load_local_avatar_b64(avatar_dir: str, hash_hex: str):
    if not avatar_dir or not hash_hex:
        return None
    p = os.path.join(avatar_dir, f"{hash_hex}.jpg")
    if os.path.isfile(p):
        try:
            with open(p, "rb") as f:
                data = f.read()
            if data and len(data) < 500_000:
                return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
        except OSError:
            pass
    return None


def _load_contacts_and_avatars(work_dir: str, avatar_dir: str = None, self_hash: str = None):
    md5_to_chat = {}
    user_names = {}
    avatars_by_id = {}
    avatars_by_name = {}
    local_avatar_hits = 0

    def register_avatar(usr, name):
        nonlocal local_avatar_hits
        b64 = _load_local_avatar_b64(avatar_dir, _md5_hex(usr))
        if not b64:
            return
        local_avatar_hits += 1
        avatars_by_id[usr] = b64
        if name and name not in avatars_by_name:
            avatars_by_name[name] = b64

    if self_hash:
        self_b64 = _load_local_avatar_b64(avatar_dir, self_hash)
        if self_b64:
            avatars_by_id["__self__"] = self_b64

    contact_db = os.path.join(work_dir, "Contact", "wccontact_new2.db")
    if os.path.exists(contact_db):
        conn = sqlite3.connect(f"file:{contact_db}?mode=ro", uri=True)
        try:
            for usr, nick, remark in conn.execute(
                "SELECT m_nsUsrName, nickname, m_nsRemark FROM WCContact"
            ):
                if not usr:
                    continue
                name = (remark or "").strip() or (nick or "").strip() or usr
                user_names[usr] = name
                md5_to_chat[_md5_hex(usr)] = (usr, name, usr.endswith("@chatroom"))
                register_avatar(usr, name)
        finally:
            conn.close()

    group_db = os.path.join(work_dir, "Group", "group_new.db")
    if os.path.exists(group_db):
        conn = sqlite3.connect(f"file:{group_db}?mode=ro", uri=True)
        try:
            for usr, nick, remark in conn.execute(
                "SELECT m_nsUsrName, nickname, m_nsRemark FROM GroupContact"
            ):
                if not usr:
                    continue
                name = (remark or "").strip() or (nick or "").strip() or usr
                user_names[usr] = name
                md5_to_chat[_md5_hex(usr)] = (usr, name, True)
                register_avatar(usr, name)
        finally:
            conn.close()

    return md5_to_chat, user_names, avatars_by_id, avatars_by_name, local_avatar_hits


def _extract_app_message(raw_text: str):
    if not raw_text:
        return "link", ""
    m_type = APP_TYPE_RE.search(raw_text)
    sub = int(m_type.group(1)) if m_type else 0
    label = APP_SUBTYPE_LABELS.get(sub, "link")
    m_title = TITLE_RE.search(raw_text)
    title = (m_title.group(1) or "").strip() if m_title else ""
    return label, title[:180]


def export_decrypted_dir(
    work_dir: str,
    out_dir: str = DEFAULT_OUT_DIR,
    year=None,
    start_date: str = None,
    end_date: str = None,
    avatar_dir: str = None,
    self_hash: str = None,
    on_progress=None,
):
    """Export decrypted macOS WeChat SQLite DBs into WeChat Insight JSONL + offline avatars.json."""
    work_dir = os.path.expanduser(work_dir)
    out_dir = os.path.expanduser(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    if not os.path.isdir(work_dir):
        raise FileNotFoundError(f"解密目录不存在：{work_dir}")

    msg_dbs = sorted(glob.glob(os.path.join(work_dir, "Message", "msg_*.db")))
    if not msg_dbs:
        raise FileNotFoundError(f"目录 {work_dir} 下未找到 Message/msg_*.db，请确认这是已解密的微信目录。")

    if year and str(year).lower() != "all":
        yr = int(year)
        start_ts = int(datetime.datetime(yr, 1, 1, 0, 0, 0).timestamp())
        end_ts = int(datetime.datetime(yr, 12, 31, 23, 59, 59).timestamp())
    else:
        start_ts = int(datetime.datetime.strptime(start_date, "%Y-%m-%d").timestamp()) if start_date else 0
        if end_date:
            end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d") + datetime.timedelta(hours=23, minutes=59, seconds=59)
            end_ts = int(end_dt.timestamp())
        else:
            end_ts = int(datetime.datetime(2099, 12, 31, 23, 59, 59).timestamp())

    if not avatar_dir:
        # Try inferring sibling Avatar directory if work_dir matches an account hash
        cand_hash = os.path.basename(work_dir.rstrip("/"))
        if len(cand_hash) == 32:
            self_hash = self_hash or cand_hash
            wx_av = os.path.expanduser(
                f"~/Library/Containers/com.tencent.xinWeChat/Data/Library/Application Support/com.tencent.xinWeChat/2.0b4.0.9/{cand_hash}/Avatar"
            )
            if os.path.isdir(wx_av):
                avatar_dir = wx_av

    if on_progress:
        on_progress(24, "正在读取联系人与本地微信头像…")

    md5_to_chat, user_names, avatars_by_id, avatars_by_name, local_avatar_hits = _load_contacts_and_avatars(
        work_dir, avatar_dir=avatar_dir, self_hash=self_hash
    )

    # Preserve existing baked offline avatars in out_dir/avatars.json if present (never overwrite local b64)
    avatar_out = os.path.join(out_dir, "avatars.json")
    if os.path.isfile(avatar_out):
        try:
            with open(avatar_out, encoding="utf-8") as f:
                old_av = json.load(f)
            for k, v in (old_av.get("by_id") or {}).items():
                if isinstance(v, str) and v.startswith("data:image/") and k not in avatars_by_id:
                    avatars_by_id[k] = v
            for k, v in (old_av.get("by_name") or {}).items():
                if isinstance(v, str) and v.startswith("data:image/") and k not in avatars_by_name:
                    avatars_by_name[k] = v
        except Exception:
            pass

    with open(avatar_out, "w", encoding="utf-8") as f:
        json.dump({"by_id": avatars_by_id, "by_name": avatars_by_name}, f, ensure_ascii=False)

    # Optional zstandard decompression for compressed msgContent blobs
    zstd_dctx = None
    try:
        import zstandard
        zstd_dctx = zstandard.ZstdDecompressor()
    except ImportError:
        pass

    records = []
    min_ts = None
    max_ts = None

    for db_idx, db_path in enumerate(msg_dbs):
        if on_progress:
            pct = 28 + int((db_idx / max(len(msg_dbs), 1)) * 34)
            on_progress(pct, f"正在解析数据库 {os.path.basename(db_path)} ({db_idx + 1}/{len(msg_dbs)})…")
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            tables = [
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Chat_%'")
                if not r[0].endswith("_dels")
            ]
            for tbl in tables:
                cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{tbl}")')}
                if not {"msgCreateTime", "messageType", "msgContent", "mesDes"}.issubset(cols):
                    continue
                chat_md5 = tbl[5:]
                chat_id, chat_name, is_group = md5_to_chat.get(chat_md5, (chat_md5, chat_md5, False))
                sql = (
                    f'SELECT msgCreateTime, messageType, msgContent, mesDes FROM "{tbl}" '
                    "WHERE msgCreateTime >= ? AND msgCreateTime <= ? ORDER BY msgCreateTime ASC"
                )
                for ts, mtype, raw_content, mes_des in conn.execute(sql, (start_ts, end_ts)):
                    if not ts:
                        continue
                    is_self = (mes_des == 0)
                    label = MSG_TYPE_MAP.get(mtype, "other")

                    text = ""
                    if isinstance(raw_content, bytes):
                        if zstd_dctx is not None and raw_content.startswith(b"\x28\xb5\x2f\xfd"):
                            try:
                                raw_content = zstd_dctx.decompress(raw_content)
                            except Exception:
                                pass
                        text = raw_content.decode("utf-8", errors="ignore")
                    elif raw_content is not None:
                        text = str(raw_content)

                    sender_id = "__self__" if is_self else chat_id
                    if is_group and not is_self and ":\n" in text:
                        head, body = text.split(":\n", 1)
                        if 2 <= len(head) <= 64 and "\n" not in head and " " not in head:
                            sender_id = head
                            text = body

                    if mtype == 49:
                        label, content = _extract_app_message(text)
                    elif mtype == 10000:
                        if "撤回了一条消息" in text:
                            label = "revoke"
                            content = "[撤回消息]"
                        elif any(k in text for k in ("你已添加了", "通过了你的朋友验证请求", "现在可以开始聊天了", "以上是打招呼的内容")):
                            label = "text"
                            content = text.strip()[:200]
                        else:
                            continue
                    elif mtype == 10002:
                        if "revokemsg" in text or "撤回" in text:
                            label = "revoke"
                            content = "[撤回消息]"
                        else:
                            continue
                    elif label == "text":
                        content = text.strip()
                    else:
                        content = ""

                    dt_str = datetime.datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M:%S")
                    if min_ts is None or ts < min_ts:
                        min_ts = ts
                    if max_ts is None or ts > max_ts:
                        max_ts = ts

                    records.append({
                        "timestamp": int(ts),
                        "datetime": dt_str,
                        "chat_id": chat_id,
                        "chat_name": chat_name,
                        "is_group": bool(is_group),
                        "is_self": bool(is_self),
                        "sender_id": sender_id,
                        "sender_name": "我" if is_self else user_names.get(sender_id, chat_name),
                        "msg_type": int(mtype) if mtype is not None else 0,
                        "msg_type_label": label,
                        "content": content,
                    })
        finally:
            conn.close()

    if not records:
        raise ValueError("所选时间范围内没有找到聊天记录，请更换年份或检查解密目录。")

    records.sort(key=lambda r: r["timestamp"])
    s_tag = datetime.datetime.fromtimestamp(int(min_ts)).strftime("%Y%m%d")
    e_tag = datetime.datetime.fromtimestamp(int(max_ts)).strftime("%Y%m%d")
    out_file = os.path.join(out_dir, f"messages_{s_tag}_{e_tag}.jsonl")

    if on_progress:
        on_progress(64, f"正在写入 {len(records):,} 条消息到本地 JSONL…")

    with open(out_file, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return {
        "jsonl_path": out_file,
        "avatar_path": avatar_out,
        "message_count": len(records),
        "local_avatars": len(avatars_by_id),
        "start_date": datetime.datetime.fromtimestamp(int(min_ts)).strftime("%Y-%m-%d"),
        "end_date": datetime.datetime.fromtimestamp(int(max_ts)).strftime("%Y-%m-%d"),
    }


def sync_and_export_mac(
    account=None,
    year=None,
    start_date=None,
    end_date=None,
    decrypt=True,
    out_dir=DEFAULT_OUT_DIR,
    chatlog_config_path=DEFAULT_CHATLOG_CONFIG,
    on_progress=None,
):
    rec = _find_account_record(account=account, chatlog_config_path=chatlog_config_path)
    if not rec:
        raise RuntimeError("未找到 ~/.chatlog/chatlog.json 账号配置，请先完成一次 chatlog 配置或使用「拖拽导入」。")

    work_dir = os.path.expanduser(str(rec.get("work_dir") or ""))
    data_dir = os.path.expanduser(str(rec.get("data_dir") or ""))
    self_hash = os.path.basename(data_dir.rstrip("/")) if data_dir else None
    avatar_dir = os.path.join(data_dir, "Avatar") if data_dir and os.path.isdir(os.path.join(data_dir, "Avatar")) else None

    if decrypt:
        run_chatlog_decrypt(rec, on_progress=on_progress)

    return export_decrypted_dir(
        work_dir=work_dir,
        out_dir=out_dir,
        year=year,
        start_date=start_date,
        end_date=end_date,
        avatar_dir=avatar_dir,
        self_hash=self_hash,
        on_progress=on_progress,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="macOS 微信聊天记录本地采集器（基于 chatlog）")
    parser.add_argument("--detect", action="store_true", help="检测当前 macOS 微信与 chatlog 环境")
    parser.add_argument("--account", help="指定 chatlog 账号名（默认取 last_account）")
    parser.add_argument("--work-dir", help="直接指定已解密微信目录（跳过 chatlog.json）")
    parser.add_argument("--year", help="筛选年份（如 2026 或 all）", default=None)
    parser.add_argument("--start-date", help="开始日期 YYYY-MM-DD")
    parser.add_argument("--end-date", help="结束日期 YYYY-MM-DD")
    parser.add_argument("--no-decrypt", action="store_true", help="跳过 chatlog decrypt，直接读取已有解密库")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="输出 JSONL 目录")
    args = parser.parse_args(argv)

    if args.detect:
        print(json.dumps(detect_environment(), ensure_ascii=False, indent=2))
        return 0

    if args.work_dir:
        res = export_decrypted_dir(
            work_dir=args.work_dir,
            out_dir=args.out_dir,
            year=args.year,
            start_date=args.start_date,
            end_date=args.end_date,
        )
    else:
        res = sync_and_export_mac(
            account=args.account,
            year=args.year,
            start_date=args.start_date,
            end_date=args.end_date,
            decrypt=not args.no_decrypt,
            out_dir=args.out_dir,
        )

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
