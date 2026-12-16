#!/usr/bin/env python3
"""Compute rich annual-report highlights (NetEase / QQ Music inspired) locally."""

import calendar
import json
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta


HAHA_RE = re.compile(r"哈+")
EMOJI_TAG_RE = re.compile(r"\[[^\]]{1,12}\]")
BOOK_CHARS = 25000  # Approx. chars in 《小王子》
DEFAULT_AVATAR_PATH = os.path.expanduser("~/.wechat-insight/data/avatars.json")

NEW_FRIEND_SIGNALS = (
    "我通过了你的朋友验证请求",
    "通过了你的朋友验证请求",
    "你已添加了",
    "现在可以开始聊天了",
    "以上是打招呼的内容",
    "请求添加你为朋友",
)

SPECIAL_DATES_2026 = {
    "2026-01-01": "元旦跨年",
    "2026-02-14": "情人节",
    "2026-02-16": "除夕夜",
    "2026-02-17": "农历春节",
    "2026-05-01": "五一劳动节",
    "2026-06-19": "端午节",
    "2026-08-19": "七夕节",
    "2026-09-25": "中秋节",
    "2026-10-01": "国庆节",
}

WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _normalize_spoken_phrase(text: str):
    s = (text or "").strip()
    if not s or s.startswith("@") or "http://" in s or "https://" in s:
        return None
    if any(sig in s for sig in NEW_FRIEND_SIGNALS):
        return None
    s_clean = EMOJI_TAG_RE.sub("", s).strip()
    s_clean = re.sub(r"[。，、！？!?~～.…\s]+$", "", s_clean)
    s_clean = re.sub(r"^[，、\s]+", "", s_clean)
    if not (2 <= len(s_clean) <= 18):
        return None
    if re.fullmatch(r"[\d\W_]+", s_clean):
        return None
    if re.fullmatch(r"[A-Za-z]{1,2}", s_clean) and s_clean.lower() != "ok":
        return None
    if not re.search(r"[\u4e00-\u9fffA-Za-z]", s_clean):
        return None
    return s_clean


def _phrase_canonical_key(phrase: str) -> str:
    low = phrase.lower()
    if re.fullmatch(r"o+k+", low):
        return "__OK__"
    if len(set(low)) == 1 and len(low) >= 2:
        return f"__REP1__{low[0]}"
    if len(low) >= 4 and len(low) % 2 == 0 and low[:2] * (len(low) // 2) == low:
        return f"__REP2__{low[:2]}"
    return re.sub(r"(.)\1+", r"\1\1", low)


def _record_phrase(bucket_totals, bucket_variants, phrase: str):
    key = _phrase_canonical_key(phrase)
    bucket_totals[key] += 1
    bucket_variants[key][phrase] += 1


def _top_merged_phrases(bucket_totals, bucket_variants, limit=10, min_count=2):
    items = []
    for key, total in sorted(bucket_totals.items(), key=lambda kv: (-kv[1], kv[0])):
        if total < min_count:
            continue
        variants = bucket_variants[key]
        rep = sorted(variants.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))[0][0]
        items.append({"text": rep, "count": total})
        if len(items) >= limit:
            break
    return items


def _is_offline_avatar(src):
    return isinstance(src, str) and src.startswith("data:image/")


def _load_avatars(input_files=None):
    """Load local offline avatars strictly from the input dataset directory.

    When explicit input_files are supplied (e.g. a sample/demo directory), do NOT
    fall back to ~/.wechat-insight/data/avatars.json so personal local avatars
    never leak into sample or third-party reports.
    """
    candidates = []
    if input_files:
        seen = set()
        for p in input_files:
            d = os.path.dirname(os.path.abspath(os.path.expanduser(p)))
            if d and d not in seen:
                seen.add(d)
                candidates.append(os.path.join(d, "avatars.json"))
    else:
        candidates.append(DEFAULT_AVATAR_PATH)

    for path in candidates:
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    raw_id = data.get("by_id", {}) or {}
                    raw_name = data.get("by_name", {}) or {}
                    # Filter strictly to local data:image/ URIs (100% pure offline)
                    by_id = {k: v for k, v in raw_id.items() if _is_offline_avatar(v)}
                    by_name = {k: v for k, v in raw_name.items() if _is_offline_avatar(v)}
                    return by_id, by_name
            except (OSError, json.JSONDecodeError):
                pass
    return {}, {}


def _iter_messages(input_files):
    for path in input_files or []:
        resolved = os.path.expanduser(path)
        if not os.path.exists(resolved):
            continue
        with open(resolved, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def _parse_dt(msg):
    ts = msg.get("timestamp")
    if ts is not None:
        try:
            return datetime.fromtimestamp(int(ts))
        except (ValueError, TypeError, OSError):
            pass
    dt_str = msg.get("datetime")
    if dt_str:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(dt_str[:19], fmt)
            except ValueError:
                continue
    return None


def _pick_chronotype(hourly_counts):
    total = sum(hourly_counts) or 1
    late_night = sum(hourly_counts[0:5]) / total
    morning = sum(hourly_counts[6:11]) / total
    afternoon = sum(hourly_counts[12:18]) / total
    evening = sum(hourly_counts[18:24]) / total

    if late_night >= 0.14:
        return {
            "title": "深夜守夜人",
            "subtitle": "凌晨的对话框，藏着你最真实的思绪",
            "badge": "深夜在线",
        }
    if evening >= 0.42:
        return {
            "title": "晚间话痨星人",
            "subtitle": "白天的沉默，都在太阳落山后慢慢打开",
            "badge": "夜幕活跃",
        }
    if morning >= 0.28:
        return {
            "title": "晨间早起派",
            "subtitle": "当许多人还在赖床，你已经开启了一天的连接",
            "badge": "晨光常客",
        }
    if afternoon >= 0.40:
        return {
            "title": "午后高能派",
            "subtitle": "阳光最足的时段，也是你最热络的时刻",
            "badge": "午后话密",
        }
    return {
        "title": "全天候在线搭子",
        "subtitle": "从早到晚节奏均匀，随时都能接住大家的讯号",
        "badge": "全时在线",
    }


def _compute_streaks(active_dates):
    if not active_dates:
        return {
            "longest_streak_days": 0,
            "streak_start": None,
            "streak_end": None,
            "quietest_gap_days": 0,
            "gap_start": None,
            "gap_end": None,
        }
    dates = sorted(active_dates)
    best_len = 1
    best_start = dates[0]
    best_end = dates[0]
    cur_len = 1
    cur_start = dates[0]

    max_gap = 0
    gap_start = None
    gap_end = None

    for i in range(1, len(dates)):
        diff = (dates[i] - dates[i - 1]).days
        if diff == 1:
            cur_len += 1
            if cur_len > best_len:
                best_len = cur_len
                best_start = cur_start
                best_end = dates[i]
        else:
            if diff - 1 > max_gap:
                max_gap = diff - 1
                gap_start = dates[i - 1] + timedelta(days=1)
                gap_end = dates[i] - timedelta(days=1)
            cur_len = 1
            cur_start = dates[i]

    return {
        "longest_streak_days": best_len,
        "streak_start": best_start.strftime("%Y-%m-%d"),
        "streak_end": best_end.strftime("%Y-%m-%d"),
        "quietest_gap_days": max_gap,
        "gap_start": gap_start.strftime("%Y-%m-%d") if gap_start else None,
        "gap_end": gap_end.strftime("%Y-%m-%d") if gap_end else None,
    }


def _longest_date_streak(date_strs):
    if not date_strs:
        return 0
    parsed = sorted(datetime.strptime(d, "%Y-%m-%d").date() for d in date_strs)
    best = 1
    cur = 1
    for i in range(1, len(parsed)):
        if (parsed[i] - parsed[i - 1]).days == 1:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 1
    return best


def _calc_median(vals):
    if not vals:
        return None
    sv = sorted(vals)
    m = len(sv) // 2
    return round(sv[m] if len(sv) % 2 else (sv[m - 1] + sv[m]) / 2.0, 1)


def _compute_weekly_summary(weekday_counts, weekday_dates):
    total = sum(weekday_counts)
    day_counts = [max(len(s), 1) for s in weekday_dates]
    daily_avgs = [round(weekday_counts[i] / day_counts[i]) for i in range(7)]
    peak_idx = max(range(7), key=lambda i: daily_avgs[i]) if total else 0
    quiet_idx = min(range(7), key=lambda i: daily_avgs[i]) if total else 0
    workday_days = sum(len(weekday_dates[i]) for i in range(5)) or 1
    weekend_days = sum(len(weekday_dates[i]) for i in range(5, 7)) or 1
    weekday_avg = sum(weekday_counts[:5]) / workday_days
    weekend_avg = sum(weekday_counts[5:]) / weekend_days

    return {
        "counts": list(weekday_counts),
        "daily_avgs": daily_avgs,
        "peak_day": WEEKDAY_NAMES[peak_idx],
        "peak_idx": peak_idx,
        "peak_count": weekday_counts[peak_idx],
        "peak_daily_avg": daily_avgs[peak_idx],
        "quiet_day": WEEKDAY_NAMES[quiet_idx],
        "quiet_daily_avg": daily_avgs[quiet_idx],
        "workday_daily_avg": round(weekday_avg),
        "weekend_daily_avg": round(weekend_avg),
        "label": (
            "周末更爱聊"
            if weekend_avg > weekday_avg * 1.05
            else ("工作日更活跃" if weekday_avg > weekend_avg * 1.05 else "工作日与周末持平")
        ),
    }


def _compute_month_covered_days(year_int, start_date_obj, end_date_obj):
    covered = []
    partial_months = []
    for m in range(1, 13):
        days_in_m = calendar.monthrange(year_int, m)[1]
        m_start = date(year_int, m, 1)
        m_end = date(year_int, m, days_in_m)
        if not start_date_obj or not end_date_obj or m_end < start_date_obj or m_start > end_date_obj:
            covered.append(0)
            continue
        ov_start = max(m_start, start_date_obj)
        ov_end = min(m_end, end_date_obj)
        ov_days = (ov_end - ov_start).days + 1
        covered.append(ov_days)
        if 0 < ov_days < days_in_m:
            partial_months.append(m)
    return covered, partial_months


def _build_persona(
    total_msgs,
    self_msgs,
    private_msgs,
    group_msgs,
    chronotype,
    haha_count,
    emoji_count,
    avg_len,
    median_latency,
    dominant_emotion,
    mbti_type,
    revoke_self=0,
    voip_total=0,
):
    self_ratio = (self_msgs / total_msgs) if total_msgs else 0.5
    private_ratio = (private_msgs / (private_msgs + group_msgs)) if (private_msgs + group_msgs) else 0.5

    stamps = [chronotype["badge"]]
    if haha_count >= 150:
        stamps.append("哈哈大户")
    if emoji_count >= 200:
        stamps.append("表情包收藏家")
    if median_latency is not None and median_latency <= 3:
        stamps.append("秒回星人")
    elif median_latency is not None and median_latency >= 20:
        stamps.append("随缘回复派")
    if revoke_self >= 50:
        stamps.append("撤回艺术家")
    if voip_total >= 30:
        stamps.append("语音通话控")
    if avg_len >= 18:
        stamps.append("认真长文党")
    elif avg_len > 0 and avg_len <= 8:
        stamps.append("短句速射王")
    if group_msgs > private_msgs:
        stamps.append("群聊气氛组")
    else:
        stamps.append("深度私聊派")
    stamps = stamps[:5]

    if chronotype["title"] == "深夜守夜人" and private_ratio >= 0.55:
        title = "深夜温柔发光体"
        quote = "白天把情绪折叠好放进口袋，到了凌晨才肯对着信任的人慢慢展开。"
    elif median_latency is not None and median_latency <= 3 and haha_count >= 100:
        title = "高能量秒回搭子"
        quote = "总能第一时间接住别人抛来的梗，和你聊天像打开一罐冰镇气泡水。"
    elif group_msgs > private_msgs:
        title = "热闹场域气氛组"
        quote = "在人声鼎沸的群聊里自在穿梭，总能找到属于自己的那份松弛与热闹。"
    elif self_ratio < 0.40:
        title = "清醒温柔倾听者"
        quote = "不急着抢话，也不吝啬回应，你用恰到好处的陪伴接住了许多人的碎碎念。"
    elif dominant_emotion == "positive":
        title = "自带阳光的聊天收藏家"
        quote = "这一年留下的字句里，藏着很多细碎的善意、笑声和值得回味的瞬间。"
    else:
        title = "松弛感人间观察家"
        quote = "不喧哗、不内耗，按自己的节奏与世界保持恰到好处的温度。"

    return {
        "title": title,
        "quote": quote,
        "stamps": stamps,
        "mbti_hint": mbti_type or "----",
    }


def _compute_relationship_trends(private_stats, month_covered_days, get_avatar):
    """Classify observable 2026 private chat trajectories without fabricating stories."""
    h1_days = sum(month_covered_days[:6])
    h2_days = sum(month_covered_days[6:])
    if h1_days < 30 or h2_days < 30:
        return {"cards": [], "counts": {}}

    h1_months = h1_days / 30.4375
    h2_months = h2_days / 30.4375

    steady = []
    rising = []
    reconnected = []
    cooling = []

    for cid, st in private_stats.items():
        if st["total"] < 40:
            continue
        m_arr = st["monthly"]
        h1_sum = sum(m_arr[:6])
        h2_sum = sum(m_arr[6:])
        h1_rate = h1_sum / h1_months
        h2_rate = h2_sum / h2_months
        active_months = [idx for idx, v in enumerate(m_arr) if v > 0]
        n_active_m = len(active_months)

        # Check silent gap >= 2 consecutive months followed by resumption in H2
        max_zero_gap = 0
        resumed_month = None
        if len(active_months) >= 2:
            for k in range(1, len(active_months)):
                gap = active_months[k] - active_months[k - 1] - 1
                if gap >= 2 and active_months[k] >= 6 and m_arr[active_months[k]] >= 10:
                    if gap > max_zero_gap:
                        max_zero_gap = gap
                        resumed_month = active_months[k] + 1

        entry_base = {
            "id": cid,
            "name": st["name"],
            "avatar": get_avatar(cid, st["name"]),
            "total": st["total"],
            "days": len(st["days"]),
            "monthly": list(m_arr),
            "h1": h1_sum,
            "h2": h2_sum,
        }

        if n_active_m >= 9 and h1_rate > 0 and 0.55 <= (h2_rate / h1_rate) <= 1.85:
            steady.append((
                st["total"],
                {
                    **entry_base,
                    "category": "steady",
                    "badge": "全年稳定联系",
                    "summary": f"全年 {n_active_m} 个月保持对话 · 共 {len(st['days'])} 天",
                },
            ))
        elif h2_sum >= 40 and (h1_sum < 15 or h2_rate >= h1_rate * 1.7):
            ratio_txt = f"下半年月均增至 {h2_rate / max(h1_rate, 1):.1f} 倍" if h1_sum >= 15 else f"下半年新热络起 {h2_sum:,} 条"
            rising.append((
                h2_sum - h1_sum,
                {
                    **entry_base,
                    "category": "rising",
                    "badge": "越聊越多",
                    "summary": f"{ratio_txt} · 全年 {st['total']:,} 条",
                },
            ))
        elif max_zero_gap >= 2 and resumed_month is not None:
            reconnected.append((
                st["total"],
                {
                    **entry_base,
                    "category": "reconnected",
                    "badge": "重新联系",
                    "summary": f"间隔 {max_zero_gap} 个月后，{resumed_month} 月重新聊起来",
                },
            ))
        elif h1_sum >= 60 and h2_rate <= h1_rate * 0.38:
            cooling.append((
                h1_sum,
                {
                    **entry_base,
                    "category": "cooling",
                    "badge": "下半年少聊",
                    "summary": f"上半年 {h1_sum:,} 条，下半年减至 {h2_sum:,} 条",
                },
            ))

    for bucket in (steady, rising, reconnected, cooling):
        bucket.sort(key=lambda x: x[0], reverse=True)

    counts = {
        "steady": len(steady),
        "rising": len(rising),
        "reconnected": len(reconnected),
        "cooling": len(cooling),
    }

    # Select up to 6 distinct spotlight cards balanced across categories (at least 1 per non-empty category)
    chosen = []
    seen_ids = set()
    buckets = [steady, rising, reconnected, cooling]
    # Round 1: top 1 from each category
    for b in buckets:
        for _, item in b:
            if item["id"] not in seen_ids:
                chosen.append(item)
                seen_ids.add(item["id"])
                break
    # Round 2: fill up to 6 cards from steady / rising / reconnected / cooling
    for b in buckets:
        if len(chosen) >= 6:
            break
        for _, item in b:
            if len(chosen) >= 6:
                break
            if item["id"] not in seen_ids:
                chosen.append(item)
                seen_ids.add(item["id"])
                break

    return {"cards": chosen, "counts": counts}


def analyze_annual_highlights(input_files, overview=None, top_contact_names=None):
    overview = overview or {}
    avatars_by_id, avatars_by_name = _load_avatars(input_files)

    def get_avatar(cid=None, name=None):
        if cid and cid in avatars_by_id:
            return avatars_by_id[cid]
        if name and name in avatars_by_name:
            return avatars_by_name[name]
        return None

    total_msgs = 0
    self_msgs = 0
    self_chars = 0
    total_chars = 0
    media_counts = Counter()
    haha_msgs = 0
    longest_haha = 0
    longest_message = None  # (chars, date, chat_id, chat_name)
    self_phrase_counts = Counter()
    self_phrase_variants = defaultdict(Counter)
    inbound_private_phrase_counts = Counter()
    inbound_private_phrase_variants = defaultdict(Counter)
    inbound_all_phrase_counts = Counter()
    inbound_all_phrase_variants = defaultdict(Counter)

    monthly_counts = [0] * 12
    monthly_self_counts = [0] * 12
    hourly_counts = [0] * 24
    hourly_self_counts = [0] * 24
    weekday_counts = [0] * 7
    weekday_self_counts = [0] * 7
    weekday_dates = [set() for _ in range(7)]
    weekday_self_dates = [set() for _ in range(7)]

    daily_counts = Counter()
    daily_self_counts = Counter()
    daily_chat_counts = defaultdict(Counter)
    chat_name_to_id = {}
    active_dates = set()
    self_active_dates = set()

    first_msg = None
    latest_msg = None
    latest_night_msg = None
    late_night_self_count = 0

    # Interaction almanac counters
    revoke_total = 0
    revoke_self = 0
    revoke_by_chat = Counter()
    voip_total = 0
    voip_by_chat = Counter()
    quote_total = 0
    quote_by_chat = Counter()
    transfer_count = 0
    redpacket_count = 0
    money_by_chat = Counter()
    sharer_by_chat = Counter()
    chat_id_to_name = {}

    verified_new_friends = set()

    private_stats = defaultdict(lambda: {
        "id": "",
        "name": "",
        "total": 0,
        "self": 0,
        "other": 0,
        "days": set(),
        "hours": Counter(),
        "monthly": [0] * 12,
        "night": 0,
        "initiated": 0,
        "other_initiated": 0,
        "latencies": [],
        "my_latencies": [],
        "their_latencies": [],
        "last_ts": None,
        "last_is_self": None,
        "first_date": None,
        "last_date": None,
        "other_phrases": Counter(),
        "other_phrase_variants": defaultdict(Counter),
        "self_phrases": Counter(),
        "self_phrase_variants": defaultdict(Counter),
    })
    group_counts = Counter()
    group_self_counts = Counter()
    group_self_days = defaultdict(set)
    group_names = {}

    for msg in _iter_messages(input_files):
        dt = _parse_dt(msg)
        if dt is None:
            continue

        total_msgs += 1
        ts = int(dt.timestamp())
        is_self = bool(msg.get("is_self"))
        is_group = bool(msg.get("is_group"))
        chat_id = str(msg.get("chat_id") or "")
        chat_name = str(msg.get("chat_name") or chat_id or "未知会话")
        label = str(msg.get("msg_type_label") or "other")
        content = str(msg.get("content") or "")

        if chat_id:
            chat_id_to_name[chat_id] = chat_name
            if chat_name not in chat_name_to_id:
                chat_name_to_id[chat_name] = chat_id

        day_key = dt.strftime("%Y-%m-%d")
        wd = dt.weekday()

        if is_self:
            self_msgs += 1
            monthly_self_counts[dt.month - 1] += 1
            hourly_self_counts[dt.hour] += 1
            weekday_self_counts[wd] += 1
            weekday_self_dates[wd].add(dt.date())
            daily_self_counts[day_key] += 1
            self_active_dates.add(dt.date())

        if not is_group and chat_id and content and any(sig in content for sig in NEW_FRIEND_SIGNALS):
            verified_new_friends.add(chat_id)

        media_counts[label] += 1
        if label == "text":
            clen = len(content.strip())
            total_chars += clen
            phrase = _normalize_spoken_phrase(content)
            if is_self:
                self_chars += clen
                hahas = HAHA_RE.findall(content)
                if hahas:
                    haha_msgs += 1
                    longest_haha = max(longest_haha, max(len(h) for h in hahas))
                if clen > 0 and (longest_message is None or clen > longest_message[0]):
                    longest_message = (clen, day_key, chat_id, chat_name)
                if phrase:
                    _record_phrase(self_phrase_counts, self_phrase_variants, phrase)
                    if not is_group and chat_id:
                        _record_phrase(
                            private_stats[chat_id]["self_phrases"],
                            private_stats[chat_id]["self_phrase_variants"],
                            phrase,
                        )
            elif phrase:
                _record_phrase(inbound_all_phrase_counts, inbound_all_phrase_variants, phrase)
                if not is_group:
                    _record_phrase(inbound_private_phrase_counts, inbound_private_phrase_variants, phrase)
                    if chat_id:
                        _record_phrase(
                            private_stats[chat_id]["other_phrases"],
                            private_stats[chat_id]["other_phrase_variants"],
                            phrase,
                        )
        elif label == "revoke":
            revoke_total += 1
            if is_self:
                revoke_self += 1
            elif chat_id and not is_group:
                revoke_by_chat[chat_id] += 1
        elif label == "voip":
            voip_total += 1
            if chat_id and not is_group:
                voip_by_chat[chat_id] += 1
        elif label == "quote":
            quote_total += 1
            if chat_id:
                quote_by_chat[chat_id] += 1
        elif label == "transfer":
            transfer_count += 1
            if chat_id and not is_group:
                money_by_chat[chat_id] += 1
        elif label == "redpacket":
            redpacket_count += 1
            if chat_id and not is_group:
                money_by_chat[chat_id] += 1
        elif label in ("link", "channels", "miniprogram"):
            if not is_self and chat_id and not is_group:
                sharer_by_chat[chat_id] += 1

        monthly_counts[dt.month - 1] += 1
        hourly_counts[dt.hour] += 1
        weekday_counts[wd] += 1
        weekday_dates[wd].add(dt.date())

        daily_counts[day_key] += 1
        daily_chat_counts[day_key][chat_name] += 1
        active_dates.add(dt.date())

        if first_msg is None or ts < first_msg[0]:
            first_msg = (ts, dt, chat_id, chat_name, is_group, is_self)
        if latest_msg is None or ts > latest_msg[0]:
            latest_msg = (ts, dt, chat_id, chat_name, is_group, is_self)

        if 0 <= dt.hour < 5 and is_self:
            late_night_self_count += 1
            mins = dt.hour * 60 + dt.minute
            if latest_night_msg is None or mins > latest_night_msg[0]:
                latest_night_msg = (mins, dt, chat_id, chat_name, is_group)

        if is_group:
            group_counts[chat_id] += 1
            group_names[chat_id] = chat_name
            if is_self:
                group_self_counts[chat_id] += 1
                group_self_days[chat_id].add(day_key)
        elif chat_id:
            st = private_stats[chat_id]
            st["id"] = chat_id
            st["name"] = chat_name
            st["total"] += 1
            st["monthly"][dt.month - 1] += 1
            if is_self:
                st["self"] += 1
            else:
                st["other"] += 1
            st["days"].add(day_key)
            st["hours"][dt.hour] += 1
            if 0 <= dt.hour < 5:
                st["night"] += 1

            if st["first_date"] is None or day_key < st["first_date"]:
                st["first_date"] = day_key
            if st["last_date"] is None or day_key > st["last_date"]:
                st["last_date"] = day_key

            if st["last_ts"] is not None:
                gap = ts - st["last_ts"]
                if gap >= 4 * 3600:
                    if is_self:
                        st["initiated"] += 1
                    else:
                        st["other_initiated"] += 1
                elif 0 < gap <= 3600 and st["last_is_self"] != is_self:
                    gap_min = gap / 60.0
                    st["latencies"].append(gap_min)
                    if is_self:
                        st["my_latencies"].append(gap_min)
                    else:
                        st["their_latencies"].append(gap_min)
            else:
                if is_self:
                    st["initiated"] += 1
                else:
                    st["other_initiated"] += 1

            st["last_ts"] = ts
            st["last_is_self"] = is_self

    start_date_obj = first_msg[1].date() if first_msg else None
    end_date_obj = latest_msg[1].date() if latest_msg else None
    start_date_str = start_date_obj.strftime("%Y-%m-%d") if start_date_obj else None
    end_date_str = end_date_obj.strftime("%Y-%m-%d") if end_date_obj else None
    year_int = latest_msg[1].year if latest_msg else datetime.now().year
    year_label = str(year_int)

    month_covered_days, partial_months = _compute_month_covered_days(year_int, start_date_obj, end_date_obj)
    monthly_daily_avgs = [
        round(monthly_counts[i] / month_covered_days[i]) if month_covered_days[i] > 0 else 0
        for i in range(12)
    ]
    monthly_self_daily_avgs = [
        round(monthly_self_counts[i] / month_covered_days[i]) if month_covered_days[i] > 0 else 0
        for i in range(12)
    ]

    peak_day = None
    if daily_counts:
        p_date, p_cnt = daily_counts.most_common(1)[0]
        p_top_chat = daily_chat_counts[p_date].most_common(1)[0][0] if daily_chat_counts[p_date] else ""
        peak_day = {
            "date": p_date,
            "count": p_cnt,
            "top_chat": p_top_chat,
            "avatar": get_avatar(chat_name_to_id.get(p_top_chat), p_top_chat),
        }

    special_days = []
    for d_key, fest_name in SPECIAL_DATES_2026.items():
        cnt = daily_counts.get(d_key, 0)
        if cnt > 0:
            tc = daily_chat_counts[d_key].most_common(1)[0][0] if daily_chat_counts[d_key] else ""
            special_days.append({
                "date": d_key,
                "label": fest_name,
                "count": cnt,
                "top_chat": tc,
                "avatar": get_avatar(chat_name_to_id.get(tc), tc),
            })
    special_days.sort(key=lambda x: x["count"], reverse=True)
    special_days = sorted(special_days[:4], key=lambda x: x["date"])

    daily_heatmap = []
    for d in sorted(daily_counts.keys()):
        top_c = daily_chat_counts[d].most_common(1)[0][0] if daily_chat_counts[d] else ""
        daily_heatmap.append({
            "d": d,
            "c": daily_counts[d],
            "s": daily_self_counts.get(d, 0),
            "t": top_c,
        })

    peak_month_idx = max(range(12), key=lambda i: monthly_counts[i]) if total_msgs else 0
    peak_month_avg_idx = max(range(12), key=lambda i: monthly_daily_avgs[i]) if total_msgs else 0

    weekly_summary = _compute_weekly_summary(weekday_counts, weekday_dates)
    weekly_self_summary = _compute_weekly_summary(weekday_self_counts, weekday_self_dates)

    # New friends detection (verified native WeChat greetings first; fallback to first_seen >= start+30d)
    if verified_new_friends:
        new_friend_ids = [cid for cid in verified_new_friends if cid in private_stats]
        new_friends_method = "verified"
    elif start_date_obj and end_date_obj and (end_date_obj - start_date_obj).days >= 45:
        cutoff = (start_date_obj + timedelta(days=30)).strftime("%Y-%m-%d")
        new_friend_ids = [cid for cid, st in private_stats.items() if st["first_date"] and st["first_date"] >= cutoff]
        new_friends_method = "first_seen"
    else:
        new_friend_ids = []
        new_friends_method = "none"

    new_friends_top = []
    for cid in sorted(new_friend_ids, key=lambda x: private_stats[x]["total"], reverse=True)[:5]:
        st = private_stats[cid]
        new_friends_top.append({
            "id": cid,
            "name": st["name"],
            "avatar": get_avatar(cid, st["name"]),
            "total": st["total"],
            "first_date": st["first_date"],
        })

    total_private = sum(s["total"] for s in private_stats.values()) or 1
    sorted_priv = sorted(private_stats.items(), key=lambda kv: kv[1]["total"], reverse=True)

    all_my_latencies = [v for s in private_stats.values() for v in s["my_latencies"]]
    all_pair_latencies = [v for s in private_stats.values() for v in s["latencies"]]
    median_reply_minutes = _calc_median(all_my_latencies) if all_my_latencies else _calc_median(all_pair_latencies)

    top_friend = None
    if sorted_priv:
        _, best = sorted_priv[0]
        peak_h = best["hours"].most_common(1)[0][0] if best["hours"] else 20
        top_friend = {
            "id": best["id"],
            "name": best["name"],
            "avatar": get_avatar(best["id"], best["name"]),
            "total": best["total"],
            "self_count": best["self"],
            "other_count": best["other"],
            "days": len(best["days"]),
            "longest_streak": _longest_date_streak(best["days"]),
            "share_pct": round(best["total"] / total_private * 100, 1),
            "peak_hour": f"{peak_h:02d}:00",
        }

    # Precompute per-friend streaks for top candidates
    friend_streaks = {}
    for cid, st in private_stats.items():
        if len(st["days"]) >= 3:
            friend_streaks[cid] = _longest_date_streak(st["days"])
        else:
            friend_streaks[cid] = len(st["days"])

    most_days_friend = None
    if private_stats:
        best_d = max(private_stats.values(), key=lambda s: (len(s["days"]), s["total"]))
        most_days_friend = {
            "id": best_d["id"],
            "name": best_d["name"],
            "avatar": get_avatar(best_d["id"], best_d["name"]),
            "days": len(best_d["days"]),
            "total": best_d["total"],
        }

    longest_streak_friend = None
    streak_candidates = [s for s in private_stats.values() if friend_streaks.get(s["id"], 0) >= 3]
    if streak_candidates:
        best_s = max(streak_candidates, key=lambda s: (friend_streaks[s["id"]], len(s["days"]), s["total"]))
        longest_streak_friend = {
            "id": best_s["id"],
            "name": best_s["name"],
            "avatar": get_avatar(best_s["id"], best_s["name"]),
            "streak_days": friend_streaks[best_s["id"]],
            "days": len(best_s["days"]),
        }

    night_companion = None
    night_candidates = [s for s in private_stats.values() if s["night"] >= 5]
    if night_candidates:
        best_n = max(night_candidates, key=lambda s: s["night"])
        night_companion = {
            "id": best_n["id"],
            "name": best_n["name"],
            "avatar": get_avatar(best_n["id"], best_n["name"]),
            "night_count": best_n["night"],
        }

    fastest_reply_friend = None
    reply_candidates = [s for s in private_stats.values() if len(s["latencies"]) >= 15]
    if reply_candidates:
        best_r = min(reply_candidates, key=lambda s: _calc_median(s["latencies"]) or 999.0)
        fastest_reply_friend = {
            "id": best_r["id"],
            "name": best_r["name"],
            "avatar": get_avatar(best_r["id"], best_r["name"]),
            "median_minutes": _calc_median(best_r["latencies"]),
            "samples": len(best_r["latencies"]),
        }

    most_initiated_friend = None
    init_candidates = [s for s in private_stats.values() if s["initiated"] >= 3]
    if init_candidates:
        best_i = max(init_candidates, key=lambda s: s["initiated"])
        most_initiated_friend = {
            "id": best_i["id"],
            "name": best_i["name"],
            "avatar": get_avatar(best_i["id"], best_i["name"]),
            "count": best_i["initiated"],
        }

    top_contacts_detailed = []
    top5_priv_sum = 0
    for cid, st in sorted_priv[:5]:
        top5_priv_sum += st["total"]
        top_contacts_detailed.append({
            "id": cid,
            "name": st["name"],
            "avatar": get_avatar(cid, st["name"]),
            "count": st["total"],
            "self_count": st["self"],
            "days": len(st["days"]),
        })
    top5_private_share_pct = round(top5_priv_sum / total_private * 100, 1) if private_stats else 0.0

    top_group = None
    top_groups = []
    if group_counts:
        for gid, gcnt in group_counts.most_common(5):
            gname = group_names.get(gid, gid)
            top_groups.append({
                "id": gid,
                "name": gname,
                "avatar": get_avatar(gid, gname),
                "count": gcnt,
                "self_count": group_self_counts.get(gid, 0),
                "self_days": len(group_self_days.get(gid, set())),
            })
        top_group = top_groups[0]

    def _top_from_counter(counter, min_val=1):
        if not counter:
            return None
        cid, cnt = counter.most_common(1)[0]
        if cnt < min_val:
            return None
        nm = chat_id_to_name.get(cid, cid)
        return {"id": cid, "name": nm, "count": cnt, "avatar": get_avatar(cid, nm)}

    interactions = {
        "revoke_total": revoke_total,
        "revoke_self": revoke_self,
        "top_revoker": _top_from_counter(revoke_by_chat, 3),
        "voip_total": voip_total,
        "top_voip_friend": _top_from_counter(voip_by_chat, 2),
        "quote_total": quote_total,
        "top_quote_chat": _top_from_counter(quote_by_chat, 5),
        "transfer_count": transfer_count,
        "redpacket_count": redpacket_count,
        "top_money_friend": _top_from_counter(money_by_chat, 2),
        "channels_count": media_counts.get("channels", 0),
        "miniprogram_count": media_counts.get("miniprogram", 0),
        "link_count": media_counts.get("link", 0),
        "file_count": media_counts.get("file", 0),
        "location_count": media_counts.get("location", 0) + media_counts.get("live_location", 0),
        "chat_forward_count": media_counts.get("chat_forward", 0),
        "top_sharer": _top_from_counter(sharer_by_chat, 5),
    }

    relationship_trends = _compute_relationship_trends(private_stats, month_covered_days, get_avatar)

    # Top 10 self spoken phrases, Top 10 inbound spoken phrases, and Top 6 friends' favorite phrases (strict min_count=2)
    self_top_phrases = _top_merged_phrases(self_phrase_counts, self_phrase_variants, limit=10, min_count=2)
    if sum(inbound_private_phrase_counts.values()) >= 20:
        inbound_top_phrases = _top_merged_phrases(
            inbound_private_phrase_counts, inbound_private_phrase_variants, limit=10, min_count=2
        )
    else:
        inbound_top_phrases = _top_merged_phrases(
            inbound_all_phrase_counts, inbound_all_phrase_variants, limit=10, min_count=2
        )

    top_friends_phrases = []
    for cid, st in sorted_priv:
        if len(top_friends_phrases) >= 6:
            break
        phrases = _top_merged_phrases(st["other_phrases"], st["other_phrase_variants"], limit=5, min_count=2)
        if not phrases:
            continue
        top_friends_phrases.append({
            "id": cid,
            "name": st["name"],
            "avatar": get_avatar(cid, st["name"]),
            "total": st["total"],
            "other_count": st["other"],
            "phrases": phrases,
        })

    # Build friend_profiles keyed by stable chat_id for Top 15 + all featured/award/trend contacts
    profile_ids = [cid for cid, st in sorted_priv[:15] if st["total"] >= 10]
    featured_objs = [
        top_friend,
        most_days_friend,
        longest_streak_friend,
        night_companion,
        fastest_reply_friend,
        most_initiated_friend,
        interactions.get("top_revoker"),
        interactions.get("top_voip_friend"),
        interactions.get("top_sharer"),
        interactions.get("top_money_friend"),
    ] + list(top_friends_phrases) + list(relationship_trends.get("cards") or []) + list(new_friends_top)
    for obj in featured_objs:
        if isinstance(obj, dict) and obj.get("id") and obj["id"] in private_stats and obj["id"] not in profile_ids:
            profile_ids.append(obj["id"])

    friend_profiles = {}
    for cid in profile_ids:
        st = private_stats[cid]
        ph_h = st["hours"].most_common(1)[0][0] if st["hours"] else 20
        other_ph = _top_merged_phrases(st["other_phrases"], st["other_phrase_variants"], limit=4, min_count=2)
        self_ph = _top_merged_phrases(st["self_phrases"], st["self_phrase_variants"], limit=4, min_count=2)
        friend_profiles[cid] = {
            "id": cid,
            "name": st["name"],
            "avatar": get_avatar(cid, st["name"]),
            "total": st["total"],
            "self_count": st["self"],
            "other_count": st["other"],
            "days": len(st["days"]),
            "longest_streak": friend_streaks.get(cid, len(st["days"])),
            "share_pct": round(st["total"] / total_private * 100, 1),
            "peak_hour": f"{ph_h:02d}:00",
            "night_count": st["night"],
            "self_initiated": st["initiated"],
            "other_initiated": st["other_initiated"],
            "median_reply_min": _calc_median(st["latencies"]),
            "my_reply_min": _calc_median(st["my_latencies"]),
            "their_reply_min": _calc_median(st["their_latencies"]),
            "my_reply_samples": len(st["my_latencies"]),
            "their_reply_samples": len(st["their_latencies"]),
            "first_date": st["first_date"],
            "last_date": st["last_date"],
            "monthly": list(st["monthly"]),
            "other_phrases": other_ph,
            "self_phrases": self_ph,
        }

    # Avatars for top contacts shown in fallback relationship slide
    top_contacts_avatars = {}
    for nm in (top_contact_names or []):
        av = get_avatar(chat_name_to_id.get(nm), nm)
        if av:
            top_contacts_avatars[nm] = av

    # Use self-sent hourly counts for personal chronotype when available
    use_self_clock = sum(hourly_self_counts) > 0
    chronotype = _pick_chronotype(hourly_self_counts if use_self_clock else hourly_counts)
    chronotype_all = _pick_chronotype(hourly_counts)
    peak_hour_self = max(range(24), key=lambda h: hourly_self_counts[h]) if use_self_clock else (
        max(range(24), key=lambda h: hourly_counts[h]) if total_msgs else 0
    )
    peak_hour_all = max(range(24), key=lambda h: hourly_counts[h]) if total_msgs else 0

    streaks = _compute_streaks(active_dates)

    # Complete 100% message type breakdown (top 5 named + "其他" remainder so sum == total_msgs)
    named_type_candidates = [
        ("纯文本", media_counts.get("text", 0), "#07c160"),
        ("图片", media_counts.get("image", 0), "#576b95"),
        ("表情包", media_counts.get("emoji", 0), "#fa9d3b"),
        ("引用回复", media_counts.get("quote", 0), "#2bd47d"),
        ("视频", media_counts.get("video", 0), "#fa5151"),
        ("语音", media_counts.get("voice", 0), "#ffc300"),
    ]
    named_nonzero = [(n, c, col) for n, c, col in named_type_candidates if c > 0]
    named_nonzero.sort(key=lambda x: x[1], reverse=True)
    top5_types = named_nonzero[:5]
    accounted = sum(c for _, c, _ in top5_types)
    other_remainder = max(total_msgs - accounted, 0)
    type_breakdown = [{"name": n, "count": c, "color": col} for n, c, col in top5_types]
    if other_remainder > 0:
        type_breakdown.append({"name": "其他", "count": other_remainder, "color": "#8c9aa8"})

    persona = _build_persona(
        total_msgs=total_msgs,
        self_msgs=self_msgs,
        private_msgs=overview.get("private_message_count", 0) or 0,
        group_msgs=overview.get("group_message_count", 0) or 0,
        chronotype=chronotype,
        haha_count=haha_msgs,
        emoji_count=media_counts.get("emoji", 0),
        avg_len=overview.get("avg_message_length", 0) or 0,
        median_latency=overview.get("median_response_latency_minutes"),
        dominant_emotion=overview.get("dominant_emotion"),
        mbti_type=overview.get("mbti_type"),
        revoke_self=revoke_self,
        voip_total=voip_total,
    )

    return {
        "year": year_label,
        "start_date": start_date_str,
        "end_date": end_date_str,
        "self_avatar": get_avatar("__self__"),
        "top_contacts_avatars": top_contacts_avatars,
        "active_days": len(active_dates),
        "self_active_days": len(self_active_dates),
        "self_messages": self_msgs,
        "self_char_count": self_chars,
        "total_char_count": total_chars,
        "little_prince_books": round(self_chars / BOOK_CHARS, 1) if self_chars else 0.0,
        "longest_message": {
            "chars": longest_message[0],
            "date": longest_message[1],
            "chat_name": longest_message[3],
        } if longest_message else None,
        "media_counts": {
            "text": media_counts.get("text", 0),
            "image": media_counts.get("image", 0),
            "emoji": media_counts.get("emoji", 0),
            "voice": media_counts.get("voice", 0),
            "link": media_counts.get("link", 0),
            "video": media_counts.get("video", 0),
        },
        "type_breakdown": type_breakdown,
        "haha_count": haha_msgs,
        "longest_haha": longest_haha,
        "self_top_phrases": self_top_phrases,
        "inbound_top_phrases": inbound_top_phrases,
        "top_friends_phrases": top_friends_phrases,
        "first_message": {
            "datetime": first_msg[1].strftime("%Y-%m-%d %H:%M"),
            "chat_name": first_msg[3],
            "is_group": first_msg[4],
            "avatar": get_avatar(first_msg[2], first_msg[3]),
        } if first_msg else None,
        "latest_message": {
            "datetime": latest_msg[1].strftime("%Y-%m-%d %H:%M"),
            "chat_name": latest_msg[3],
            "is_group": latest_msg[4],
        } if latest_msg else None,
        "peak_day": peak_day,
        "latest_night": {
            "time": latest_night_msg[1].strftime("%H:%M"),
            "date": latest_night_msg[1].strftime("%Y-%m-%d"),
            "chat_name": latest_night_msg[3],
            "avatar": get_avatar(latest_night_msg[2], latest_night_msg[3]),
            "late_night_self_count": late_night_self_count,
        } if latest_night_msg else None,
        "streaks": streaks,
        "daily_heatmap": daily_heatmap,
        "special_days": special_days,
        "monthly_counts": monthly_counts,
        "monthly_self_counts": monthly_self_counts,
        "monthly_daily_avgs": monthly_daily_avgs,
        "monthly_self_daily_avgs": monthly_self_daily_avgs,
        "month_covered_days": month_covered_days,
        "partial_months": partial_months,
        "peak_month": peak_month_idx + 1,
        "peak_month_avg": peak_month_avg_idx + 1,
        "hourly_counts": hourly_counts,
        "hourly_self_counts": hourly_self_counts,
        "peak_hour": peak_hour_self,
        "peak_hour_all": peak_hour_all,
        "weekday_counts": weekday_counts,
        "weekday_self_counts": weekday_self_counts,
        "weekly": weekly_summary,
        "weekly_self": weekly_self_summary,
        "weekend_vs_weekday": weekly_summary["label"],
        "chronotype": chronotype,
        "chronotype_all": chronotype_all,
        "new_friends_count": len(new_friend_ids),
        "new_friends_method": new_friends_method,
        "new_friends_top": new_friends_top,
        "median_reply_minutes": median_reply_minutes,
        "top_friend": top_friend,
        "most_days_friend": most_days_friend,
        "longest_streak_friend": longest_streak_friend,
        "night_companion": night_companion,
        "fastest_reply_friend": fastest_reply_friend,
        "most_initiated_friend": most_initiated_friend,
        "top_contacts_detailed": top_contacts_detailed,
        "top5_private_share_pct": top5_private_share_pct,
        "top_group": top_group,
        "top_groups": top_groups,
        "relationship_trends": relationship_trends,
        "friend_profiles": friend_profiles,
        "interactions": interactions,
        "persona": persona,
    }
