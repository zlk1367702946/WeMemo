#!/usr/bin/env python3
"""Universal local importer for JSONL / JSON / CSV WeChat chat exports.

Normalizes exports from chatlog, MemoTrace, WeFlow, or custom CSV/JSON/JSONL
files into the canonical WeChat Insight JSONL format, 100% offline.
"""

import argparse
import csv
import datetime
import json
import os


MSG_TYPE_NUM_TO_LABEL = {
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

MSG_TYPE_STR_ALIAS = {
    "text": "text",
    "文本": "text",
    "文字": "text",
    "image": "image",
    "img": "image",
    "图片": "image",
    "voice": "voice",
    "audio": "voice",
    "语音": "voice",
    "video": "video",
    "视频": "video",
    "emoji": "emoji",
    "sticker": "emoji",
    "表情": "emoji",
    "表情包": "emoji",
    "quote": "quote",
    "引用": "quote",
    "revoke": "revoke",
    "撤回": "revoke",
    "voip": "voip",
    "通话": "voip",
    "link": "link",
    "链接": "link",
    "file": "file",
    "文件": "file",
    "transfer": "transfer",
    "转账": "transfer",
    "redpacket": "redpacket",
    "红包": "redpacket",
    "location": "location",
    "定位": "location",
    "channels": "channels",
    "视频号": "channels",
    "miniprogram": "miniprogram",
    "小程序": "miniprogram",
}


def _pick(row, keys, default=None):
    for k in keys:
        if k in row and row[k] not in (None, ""):
            return row[k]
    return default


def _parse_bool(val):
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return int(val) != 0
    s = str(val or "").strip().lower()
    return s in ("1", "true", "yes", "y", "self", "out", "outbound", "sent", "我", "发送")


def _parse_timestamp_and_dt(row):
    raw_ts = _pick(row, ("timestamp", "CreateTime", "createTime", "time", "ts"))
    if raw_ts is not None:
        try:
            ts_f = float(raw_ts)
            if ts_f > 1e12:
                ts_f /= 1000.0
            if ts_f > 1e8:
                ts_i = int(ts_f)
                return ts_i, datetime.datetime.fromtimestamp(ts_i)
        except (ValueError, TypeError, OSError):
            pass

    raw_dt = _pick(row, ("datetime", "StrTime", "strTime", "date", "created_at", "send_time", "时间"))
    if raw_dt:
        s = str(raw_dt).strip().replace("T", " ").replace("/", "-")
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d",
        ):
            try:
                dt = datetime.datetime.strptime(s[:19], fmt)
                return int(dt.timestamp()), dt
            except ValueError:
                continue
    return None, None


def _normalize_label(row):
    raw_lbl = _pick(row, ("msg_type_label", "type_name", "msgTypeName", "消息类型"))
    if raw_lbl:
        low = str(raw_lbl).strip().lower()
        if low in MSG_TYPE_STR_ALIAS:
            return MSG_TYPE_STR_ALIAS[low]
    raw_num = _pick(row, ("msg_type", "Type", "type", "messageType"))
    if raw_num is not None:
        try:
            return MSG_TYPE_NUM_TO_LABEL.get(int(raw_num), "other")
        except (ValueError, TypeError):
            low = str(raw_num).strip().lower()
            if low in MSG_TYPE_STR_ALIAS:
                return MSG_TYPE_STR_ALIAS[low]
    return "text"


def normalize_record(row, fallback_chat_name="导入会话"):
    ts, dt = _parse_timestamp_and_dt(row)
    if ts is None or dt is None:
        return None

    chat_id = str(_pick(row, ("chat_id", "talker", "StrTalker", "room_id", "contact_id", "session_id"), "") or "")
    chat_name = str(
        _pick(row, ("chat_name", "Remark", "remark", "NickName", "nickName", "talkerName", "contact_name", "会话名称", "好友"), "")
        or chat_id
        or fallback_chat_name
    ).strip()
    if not chat_id:
        chat_id = chat_name

    raw_is_group = _pick(row, ("is_group", "isChatRoom", "is_chatroom"))
    if raw_is_group is not None:
        is_group = _parse_bool(raw_is_group)
    else:
        is_group = chat_id.endswith("@chatroom") or ("群" in chat_name and chat_id.endswith("@chatroom"))

    raw_self = _pick(row, ("is_self", "IsSender", "is_sender", "isSelf", "from_me", "是否本人"))
    if raw_self is not None:
        is_self = _parse_bool(raw_self)
    else:
        direction = str(_pick(row, ("direction", "方向"), "") or "").strip().lower()
        is_self = direction in ("out", "outbound", "sent", "self", "发", "发出")

    label = _normalize_label(row)
    content = str(_pick(row, ("content", "StrContent", "strContent", "message", "text", "内容", "消息内容"), "") or "").strip()
    sender_id = str(_pick(row, ("sender_id", "sender", "Sender"), "__self__" if is_self else chat_id) or "")
    sender_name = str(_pick(row, ("sender_name", "SenderName", "发送者"), "我" if is_self else chat_name) or "")

    return {
        "timestamp": ts,
        "datetime": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "chat_id": chat_id,
        "chat_name": chat_name,
        "is_group": bool(is_group),
        "is_self": bool(is_self),
        "sender_id": sender_id,
        "sender_name": sender_name,
        "msg_type": int(_pick(row, ("msg_type", "Type", "messageType"), 1) or 1)
        if str(_pick(row, ("msg_type", "Type", "messageType"), "1")).isdigit()
        else 1,
        "msg_type_label": label,
        "content": content,
    }


def _iter_raw_rows(input_path: str):
    ext = os.path.splitext(input_path)[1].lower()
    if ext == ".csv":
        with open(input_path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                yield row
        return

    if ext == ".json":
        with open(input_path, encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, list):
            for row in data:
                if isinstance(row, dict):
                    yield row
        elif isinstance(data, dict):
            for key in ("messages", "items", "data", "records"):
                if isinstance(data.get(key), list):
                    for row in data[key]:
                        if isinstance(row, dict):
                            yield row
                    return
        return

    # Default: JSONL / NDJSON
    with open(input_path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    yield obj
            except json.JSONDecodeError:
                continue


def import_chat_file(
    input_path: str,
    out_dir: str,
    year=None,
    start_date: str = None,
    end_date: str = None,
    on_progress=None,
):
    input_path = os.path.expanduser(input_path)
    out_dir = os.path.expanduser(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"导入文件不存在：{input_path}")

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

    if on_progress:
        on_progress(25, f"正在解析导入文件 {os.path.basename(input_path)}…")

    fallback_name = os.path.splitext(os.path.basename(input_path))[0] or "导入会话"
    records = []
    min_ts = None
    max_ts = None
    for raw in _iter_raw_rows(input_path):
        rec = normalize_record(raw, fallback_chat_name=fallback_name)
        if rec is None:
            continue
        ts = rec["timestamp"]
        if ts < start_ts or ts > end_ts:
            continue
        records.append(rec)
        if min_ts is None or ts < min_ts:
            min_ts = ts
        if max_ts is None or ts > max_ts:
            max_ts = ts

    if not records:
        raise ValueError("未能从导入文件中解析出有效聊天记录（请检查文件格式与年份范围）。")

    records.sort(key=lambda r: r["timestamp"])
    s_tag = datetime.datetime.fromtimestamp(int(min_ts)).strftime("%Y%m%d")
    e_tag = datetime.datetime.fromtimestamp(int(max_ts)).strftime("%Y%m%d")
    out_file = os.path.join(out_dir, f"messages_import_{s_tag}_{e_tag}.jsonl")

    if on_progress:
        on_progress(58, f"正在写入 {len(records):,} 条标准化记录…")

    with open(out_file, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return {
        "jsonl_path": out_file,
        "message_count": len(records),
        "start_date": datetime.datetime.fromtimestamp(int(min_ts)).strftime("%Y-%m-%d"),
        "end_date": datetime.datetime.fromtimestamp(int(max_ts)).strftime("%Y-%m-%d"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="通用微信聊天记录导入器（JSONL / JSON / CSV）")
    parser.add_argument("--input", "-i", required=True, help="待导入的 JSONL / JSON / CSV 文件")
    parser.add_argument("--out-dir", default=os.path.expanduser("~/.wechat-insight/data"), help="输出目录")
    parser.add_argument("--year", default=None, help="筛选年份（如 2026 或 all）")
    parser.add_argument("--start-date", default=None, help="开始日期 YYYY-MM-DD")
    parser.add_argument("--end-date", default=None, help="结束日期 YYYY-MM-DD")
    args = parser.parse_args(argv)
    res = import_chat_file(
        input_path=args.input,
        out_dir=args.out_dir,
        year=args.year,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
