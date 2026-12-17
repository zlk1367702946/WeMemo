#!/usr/bin/env python3
"""把 report payload 渲染成"叙事版滑动年报"——单文件、零依赖、零联网的 WeUI 风格 HTML。"""

import html
import json
from datetime import date, timedelta


EMOTION_ROWS = [
    ("positive", "积极", "linear-gradient(90deg,#95ec69,#07c160)"),
    ("neutral", "平稳", "linear-gradient(90deg,#7d90a9,#576b95)"),
    ("negative", "消极", "var(--berry)"),
    ("anxious", "焦虑", "linear-gradient(90deg,var(--sun),var(--tangerine))"),
    ("angry", "愤怒", "linear-gradient(90deg,var(--tangerine),var(--berry))"),
]

LETTER_DESC = {
    "E": "外向", "I": "内向",
    "S": "务实", "N": "直觉",
    "T": "理性", "F": "重情",
    "J": "计划", "P": "随性",
}

FOLLOWUP_TAG_CLASS = {
    "商业": "sand",
    "报价": "sand",
    "负面": "neg",
}

TREND_BADGE_CLASS = {
    "steady": "tb-steady",
    "rising": "tb-rising",
    "reconnected": "tb-reconn",
    "cooling": "tb-cool",
}

TREND_STROKE = {
    "steady": "#07c160",
    "rising": "#07c160",
    "reconnected": "#576b95",
    "cooling": "#8c9aa8",
}


def esc(value):
    return html.escape(str(value if value is not None else ""))


def _avatar_html(src, name, size_cls="av-md"):
    label = (name or "?").strip()
    initial = label[0].upper() if label else "?"
    fallback = f'<span class="av-fallback">{esc(initial)}</span>'
    # Pure offline guarantee: only embed local data:image/ URIs
    if isinstance(src, str) and src.startswith("data:image/"):
        img = (
            f'<img src="{esc(src)}" alt="{esc(label)}" '
            'loading="lazy" onerror="this.style.display=\'none\';this.nextElementSibling.style.display=\'grid\';" />'
        )
        return f'<span class="av {size_cls}">{img}<span class="av-fallback" style="display:none">{esc(initial)}</span></span>'
    return f'<span class="av {size_cls}">{fallback}</span>'


def _safe_pct(value, total, floor=2.0):
    """value 占 total 的百分比；value <= 0 时返回 0，避免把零值误画成非零进度条。"""
    if not total or not value or value <= 0:
        return 0.0
    pct = value / total * 100.0
    return max(pct, floor)


def _num(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _sparkline_svg(monthly, stroke="#07c160", width=180, height=34):
    vals = list(monthly or [])
    if len(vals) < 2:
        vals = [0] * 12
    max_v = max(vals) or 1
    pad_x = 4.0
    pad_y = 4.0
    pw = width - pad_x * 2
    ph = height - pad_y * 2
    step = pw / (len(vals) - 1)
    pts = []
    for i, v in enumerate(vals):
        x = pad_x + i * step
        y = pad_y + ph - (v / max_v) * ph
        pts.append((x, y))
    d = f"M {pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        mx = (x0 + x1) / 2.0
        d += f" C {mx:.1f},{y0:.1f} {mx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    area = f"{d} L {pts[-1][0]:.1f},{pad_y + ph:.1f} L {pts[0][0]:.1f},{pad_y + ph:.1f} Z"
    peak_i = max(range(len(vals)), key=lambda i: vals[i])
    px, py = pts[peak_i]
    return (
        f'<svg class="spark-svg" viewBox="0 0 {width} {height}" preserveAspectRatio="none" aria-hidden="true">'
        f'<path d="{area}" fill="{stroke}" fill-opacity="0.12"/>'
        f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.6" fill="{stroke}"/>'
        "</svg>"
    )


def _friend_trigger_attrs(chat_id, profiles):
    if chat_id and chat_id in profiles:
        return f' data-friend-id="{esc(chat_id)}" role="button" tabindex="0"'
    return ""


# ---------------------------------------------------------------------------
# CSS / JS: Pure WeChat WeUI (Light & Dark), GPU Full-Page Deck + Mobile Scroll
# ---------------------------------------------------------------------------
SLIDES_CSS = """
:root {
  color-scheme: light dark;
  /* Official WeUI Light / Dark Palette via modern light-dark() */
  --paper: light-dark(#ededed, #111111);
  --paper-2: light-dark(#f7f7f7, #191919);
  --ink: light-dark(rgba(0, 0, 0, 0.90), rgba(255, 255, 255, 0.90));
  --ink-soft: light-dark(rgba(0, 0, 0, 0.56), rgba(255, 255, 255, 0.58));
  --ink-faint: light-dark(rgba(0, 0, 0, 0.36), rgba(255, 255, 255, 0.34));
  --coral: #07c160;        /* WeChat Brand Green */
  --wx-bubble: light-dark(#95ec69, #286e46);
  --wx-bubble-ink: light-dark(#111111, rgba(255, 255, 255, 0.94));
  --tangerine: light-dark(#fa9d3b, #f2a93b);
  --berry: #fa5151;
  --teal: light-dark(#576b95, #7d90a9);
  --sun: #ffc300;
  --line: light-dark(rgba(0, 0, 0, 0.08), rgba(255, 255, 255, 0.09));
  --card: light-dark(#ffffff, #222222);
  --chat-bg: light-dark(#ededed, #181818);
  --pill-bg: light-dark(rgba(0, 0, 0, 0.05), rgba(255, 255, 255, 0.07));
  --hm-0: light-dark(#dfdfdf, #2b2b2b);
  --hm-1: light-dark(#c6f6d5, #163b25);
  --hm-2: light-dark(#7ae59a, #1d6438);
  --hm-3: #07c160;
  --hm-4: light-dark(#04783b, #5be095);

  --font-serif: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", "Microsoft YaHei", sans-serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", "Microsoft YaHei", sans-serif;
  --font-num: "SF Pro Display", -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif;

  --ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);
  --duration-normal: 0.7s;
  --title-size: clamp(1.5rem, 4.8vw, 3.8rem);
  --h2-size: clamp(1.2rem, 3vw, 2.25rem);
  --h3-size: clamp(1rem, 2.2vw, 1.55rem);
  --body-size: clamp(0.78rem, 1.35vw, 1.05rem);
  --small-size: clamp(0.68rem, 0.95vw, 0.85rem);
}
:root:has(> head > meta[name="color-scheme"][content="dark"]) { color-scheme: dark; }
:root:has(> head > meta[name="color-scheme"][content="light"]) { color-scheme: light; }

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  -webkit-font-smoothing: antialiased;
  transition: background .3s ease, color .3s ease;
}

html, body { height: 100%; overflow: hidden; }
.deck {
  width: 100%; height: 100%;
  transition: transform 0.65s var(--ease-out-expo);
  will-change: transform;
}
.slide {
  width: 100%; height: 100%; overflow: hidden;
  display: flex; flex-direction: column; position: relative;
}
.slide:nth-child(even) { background: var(--paper-2); }
.slide-content {
  flex: 1; display: flex; flex-direction: column; justify-content: center;
  width: 100%; max-width: 1120px; margin: 0 auto;
  max-height: 100%; overflow: hidden;
  padding: clamp(3.5rem, 6.8vh, 4.8rem) clamp(1.25rem, 5vw, 4.2rem) clamp(2.6rem, 5vh, 3.6rem);
}
@media (max-height: 800px) {
  .slide-content { padding: 3.3rem clamp(1.2rem, 4.5vw, 3.5rem) 2.2rem; }
  h2 { margin-bottom: clamp(.5rem, 1.3vh, 1rem); }
  .kicker { margin-bottom: .45rem; }
  .pm-row { padding: 3px .55rem; }
  .fp-card .fp-head { padding: .42rem .7rem; }
  .fp-body { padding: .5rem .7rem .6rem; }
  .alm-tile { padding: .58rem .85rem; }
}
@media (max-height: 680px) {
  :root { --title-size: clamp(1.25rem, 4vw, 2.3rem); --h2-size: clamp(1.05rem, 2.6vw, 1.65rem); --body-size: clamp(0.72rem, 1.15vw, 0.92rem); }
  .slide-content { padding: 3rem clamp(1rem, 3.5vw, 2.5rem) 1.8rem; }
  .bar-chart { height: clamp(105px, 24vh, 165px); }
}
/* Mobile: make tall slides cleanly scrollable instead of clipping top/bottom */
@media (max-width: 768px) {
  .nav-dots { display: none; }
  .wx-top-brand { padding: 4px 8px; font-size: 11px; }
  .slide-content {
    justify-content: flex-start;
    overflow-y: auto;
    -webkit-overflow-scrolling: touch;
    padding: 3.7rem 1.05rem 3.4rem;
  }
}
@media (max-width: 600px) {
  :root { --title-size: clamp(1.4rem, 8vw, 2.4rem); }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; transition-duration: 0.01ms !important; }
  .deck { transition: none !important; }
  html { scroll-behavior: auto; }
}

.glow { position: absolute; border-radius: 50%; filter: blur(90px); opacity: 0.16; pointer-events: none; z-index: 0; animation: glowFloat 12s ease-in-out infinite alternate; }
.glow:nth-child(2) { animation-delay: -5s; animation-duration: 15s; }
@keyframes glowFloat {
  0% { transform: translate(0, 0) scale(1); }
  50% { transform: translate(2.5vw, -2vh) scale(1.06); }
  100% { transform: translate(-2vw, 2.5vh) scale(0.96); }
}
.glow.coral { background: radial-gradient(circle, var(--coral), transparent 70%); }
.glow.teal  { background: radial-gradient(circle, #95ec69, transparent 70%); }
.glow.berry { background: radial-gradient(circle, var(--coral), transparent 70%); }
.glow.sun   { background: radial-gradient(circle, #95ec69, transparent 70%); }
.slide-content > * { position: relative; z-index: 1; }

.wx-top-brand { position: fixed; top: clamp(12px, 2vh, 22px); left: clamp(14px, 2.5vw, 30px); display: inline-flex; align-items: center; gap: 7px; font-size: var(--small-size); font-weight: 600; color: var(--ink-soft); z-index: 100; background: var(--card); border: 1px solid var(--line); padding: 5px 11px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,.04); }
.wx-top-brand svg { width: 18px; height: 18px; flex: 0 0 auto; }
.top-right-bar { position: fixed; top: clamp(12px, 2vh, 22px); right: clamp(14px, 2.5vw, 30px); display: inline-flex; align-items: center; gap: 8px; z-index: 120; }
.theme-btn { border: 1px solid var(--line); background: var(--card); color: var(--ink-soft); font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 8px; cursor: pointer; transition: all .2s ease; }
.theme-btn:hover { color: var(--coral); border-color: var(--coral); }
.slide-counter { font-family: var(--font-num); font-size: var(--small-size); font-weight: 700; color: var(--ink-faint); letter-spacing: .1em; }
.slide-counter b { color: var(--coral); }

/* WeUI Chapter Table of Contents Drawer */
.toc-panel { position: fixed; top: clamp(48px, 6.5vh, 62px); right: clamp(14px, 2.5vw, 30px); width: min(300px, calc(100vw - 28px)); max-height: 76vh; overflow-y: auto; background: var(--card); border: 1px solid var(--line); border-radius: 12px; box-shadow: 0 14px 36px rgba(0,0,0,.14); padding: .75rem .85rem; z-index: 150; opacity: 0; transform: translateY(-8px) scale(.98); pointer-events: none; transition: opacity .2s ease, transform .22s var(--ease-out-expo); }
.toc-panel.open { opacity: 1; transform: translateY(0) scale(1); pointer-events: auto; }
.toc-group { margin-bottom: .6rem; }
.toc-group:last-child { margin-bottom: 0; }
.toc-ch { font-size: 11px; font-weight: 700; color: var(--ink-faint); letter-spacing: .08em; padding: .2rem .35rem .3rem; }
.toc-items { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
.toc-item { display: flex; align-items: center; gap: 6px; width: 100%; border: 1px solid var(--line); background: var(--paper-2); color: var(--ink-soft); font-size: 12px; font-weight: 500; padding: 5px 8px; border-radius: 7px; cursor: pointer; text-align: left; transition: all .15s ease; }
.toc-item:hover { border-color: var(--coral); color: var(--coral); }
.toc-item.active { background: var(--wx-bubble); border-color: transparent; color: var(--wx-bubble-ink); font-weight: 700; }
.toc-idx { font-family: var(--font-num); font-size: 11px; opacity: .65; font-variant-numeric: tabular-nums; }

/* WeUI Segmented Controls (总量/日均, 全部/我发出的) */
.slide-head-row { display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: .6rem 1rem; margin-bottom: clamp(.6rem, 1.5vh, 1.1rem); max-width: 960px; width: 100%; }
.slide-head-row h2 { margin-bottom: 0; }
.seg-group { display: inline-flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.seg-bar { display: inline-flex; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 2px; gap: 2px; box-shadow: 0 1px 4px rgba(0,0,0,.03); }
.seg-btn { border: none; background: transparent; color: var(--ink-soft); font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 6px; cursor: pointer; transition: all .18s ease; }
.seg-btn:hover { color: var(--ink); }
.seg-btn.active { background: var(--coral); color: #fff; }

.reveal { opacity: 0; transform: translateY(26px); transition: opacity var(--duration-normal) var(--ease-out-expo), transform var(--duration-normal) var(--ease-out-expo); }
.slide.visible .reveal { opacity: 1; transform: translateY(0); }
@supports (transition-delay: calc(sibling-index() * 0.1s)) {
  .slide.visible .reveal { transition-delay: calc((sibling-index() - 1) * 0.09s + 0.05s); }
}
@supports not (transition-delay: calc(sibling-index() * 0.1s)) {
  .slide.visible .reveal:nth-child(1) { transition-delay: .05s; }
  .slide.visible .reveal:nth-child(2) { transition-delay: .14s; }
  .slide.visible .reveal:nth-child(3) { transition-delay: .23s; }
  .slide.visible .reveal:nth-child(4) { transition-delay: .32s; }
  .slide.visible .reveal:nth-child(5) { transition-delay: .41s; }
  .slide.visible .reveal:nth-child(6) { transition-delay: .50s; }
}

.progress-bar { position: fixed; top: 0; left: 0; height: 3px; width: 0; background: linear-gradient(90deg, #95ec69, #07c160); z-index: 100; transition: width .2s ease; }

.nav-dots { position: fixed; right: clamp(12px, 2vw, 28px); top: 50%; transform: translateY(-50%); display: flex; flex-direction: column; gap: 9px; z-index: 100; }
.nav-dots button { width: 8px; height: 8px; border-radius: 50%; border: 1.5px solid var(--ink-faint); background: transparent; cursor: pointer; padding: 0; transition: all .3s ease; position: relative; }
.nav-dots button.active { background: var(--coral); border-color: var(--coral); transform: scale(1.45); }
.nav-dots button::before { content: attr(aria-label); position: absolute; right: 18px; top: 50%; transform: translateY(-50%) translateX(6px); background: var(--ink); color: var(--card); font-size: 11px; padding: 2px 7px; border-radius: 6px; white-space: nowrap; opacity: 0; pointer-events: none; transition: all .2s ease; }
.nav-dots button:hover::before { opacity: .92; transform: translateY(-50%) translateX(0); }

.scroll-cue { display: inline-flex; align-items: center; gap: .5rem; margin-top: clamp(1rem, 2.6vh, 1.8rem); font-size: var(--body-size); color: #fff; background: var(--coral); font-weight: 600; letter-spacing: .04em; cursor: pointer; border: none; padding: .65rem 1.4rem; border-radius: 8px; box-shadow: 0 6px 18px rgba(7,193,96,.25); transition: transform .2s ease, filter .2s ease; }
.scroll-cue:hover { filter: brightness(1.05); transform: translateY(-2px); }

/* Cover Two-Column Editorial Hero + Realistic Mini WeChat Window */
.cover-grid { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(1.8rem, 4.5vw, 3.8rem); align-items: stretch; max-width: 980px; width: 100%; }
@media (max-width: 840px) { .cover-grid { grid-template-columns: 1fr; gap: 1.2rem; } }
.cover-left { display: flex; flex-direction: column; justify-content: space-between; align-items: flex-start; padding: .15rem 0; }
.cover-top { display: flex; flex-direction: column; align-items: flex-start; }
.cover-title { font-size: clamp(2rem, 4.4vw, 3.35rem); line-height: 1.15; letter-spacing: -.01em; color: var(--ink); }
.cover-title span { color: var(--coral); font-family: var(--font-num); }
.cover-sub { font-size: var(--body-size); color: var(--ink-soft); margin-top: clamp(.7rem, 1.8vh, 1.15rem); line-height: 1.65; max-width: 34ch; }
.cover-chat-card { background: var(--chat-bg); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; box-shadow: 0 8px 28px rgba(0,0,0,.07); width: 100%; display: flex; flex-direction: column; justify-content: space-between; min-height: clamp(260px, 36vh, 320px); }
.cc-bar { display: flex; align-items: center; justify-content: space-between; padding: .62rem .95rem; background: var(--card); border-bottom: 1px solid var(--line); font-size: 13px; font-weight: 700; color: var(--ink); }
.cc-dots { letter-spacing: 2px; color: var(--ink-faint); font-weight: 900; }
.cc-body { flex: 1; padding: 1rem .95rem; display: flex; flex-direction: column; justify-content: center; gap: .82rem; }
.cc-time { text-align: center; }
.cc-input { display: flex; align-items: center; gap: .55rem; padding: .52rem .85rem; background: var(--paper-2); border-top: 1px solid var(--line); }
.cc-input-box { flex: 1; height: 28px; border-radius: 6px; background: var(--card); border: 1px solid var(--line); }
.cc-input-dot { width: 20px; height: 20px; border-radius: 50%; border: 1.5px solid var(--ink-faint); opacity: .5; }

/* Overview Clear 3-Tier Visual Hierarchy */
.ov-layout { display: flex; flex-direction: column; gap: clamp(.7rem, 1.8vh, 1.15rem); max-width: 980px; width: 100%; }
.ov-hero { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: clamp(1rem, 2.4vw, 1.75rem); box-shadow: 0 4px 18px rgba(0,0,0,.04); display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 1rem; }
.ov-hero-num { font-family: var(--font-num); font-weight: 800; font-size: clamp(2.8rem, 7vw, 5.2rem); line-height: .95; color: var(--coral); font-variant-numeric: tabular-nums; }
.ov-hero-cap { font-size: var(--body-size); color: var(--ink-soft); margin-top: .35rem; font-weight: 500; }
.ov-hero-aside { display: flex; flex-direction: column; align-items: flex-end; gap: .4rem; text-align: right; }
@media (max-width: 640px) { .ov-hero-aside { align-items: flex-start; text-align: left; } }
.ov-book-badge { display: inline-flex; align-items: baseline; gap: .35rem; padding: .42rem .9rem; border-radius: 8px; background: var(--wx-bubble); color: var(--wx-bubble-ink); font-size: var(--small-size); font-weight: 600; }
.ov-book-badge b { font-family: var(--font-num); font-size: 1.18em; font-weight: 800; }
.ov-sub-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.6rem, 1.5vw, 1rem); }
@media (max-width: 680px) { .ov-sub-grid { grid-template-columns: 1fr 1fr; } }
.ov-sub-card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: clamp(.75rem, 1.8vw, 1.2rem); box-shadow: 0 2px 10px rgba(0,0,0,.03); transition: transform .2s ease; }
.ov-sub-card:hover { transform: translateY(-2px); }
.ov-sub-k { font-size: var(--small-size); color: var(--ink-faint); font-weight: 600; }
.ov-sub-v { font-family: var(--font-num); font-weight: 800; font-size: clamp(1.5rem, 3.2vw, 2.3rem); color: var(--ink); line-height: 1.1; margin-top: .25rem; font-variant-numeric: tabular-nums; }
.ov-sub-v.teal { color: var(--teal); }
.ov-sub-v.green { color: var(--coral); }
.ov-sub-v .unit { font-family: var(--font-sans); font-size: .42em; color: var(--ink-soft); font-weight: 500; margin-left: .2em; }
.ov-sub-note { font-size: 11px; color: var(--ink-faint); margin-top: .22rem; }
.ov-detail-row { display: flex; flex-wrap: wrap; gap: clamp(.45rem, 1vw, .7rem); }

.wx-time-pill { display: inline-block; font-size: 12px; color: var(--ink-faint); background: var(--pill-bg); padding: 2px 10px; border-radius: 4px; }
.wx-msg-row { display: flex; align-items: flex-start; gap: 10px; }
.wx-msg-row.self { justify-content: flex-end; }
.wx-bubble { position: relative; padding: 10px 14px; font-size: var(--body-size); line-height: 1.55; max-width: 82%; border-radius: 8px; box-shadow: 0 1px 4px rgba(0,0,0,.05); }
.wx-bubble.other { background: var(--card); color: var(--ink); border: 1px solid var(--line); }
.wx-bubble.self { background: var(--wx-bubble); color: var(--wx-bubble-ink); font-weight: 500; }

/* Sleek intermittent animated chevron indicator */
.scroll-hint-btn { position: fixed; bottom: clamp(10px, 1.8vh, 20px); left: 50%; transform: translateX(-50%); width: 36px; height: 28px; display: grid; place-items: center; background: none; border: none; color: var(--ink-faint); cursor: pointer; z-index: 100; transition: opacity .35s ease, color .2s ease; }
.scroll-hint-btn:hover { color: var(--coral); }
.scroll-hint-btn.hidden { opacity: 0; pointer-events: none; }
.scroll-hint-btn svg { width: 22px; height: 22px; }
.scroll-hint-btn .chev-1 { animation: chevPulse 3.6s ease-in-out infinite; }
.scroll-hint-btn .chev-2 { animation: chevPulse 3.6s ease-in-out .18s infinite; }
@keyframes chevPulse {
  0%, 58%, 100% { transform: translateY(0); opacity: .35; }
  74% { transform: translateY(4px); opacity: .95; }
  88% { transform: translateY(0); opacity: .4; }
}

.kicker { display: inline-flex; align-items: center; gap: .5rem; font-size: var(--small-size); letter-spacing: .24em; text-transform: uppercase; color: var(--coral); font-weight: 700; margin-bottom: clamp(.55rem, 1.4vh, 1.05rem); }
h1, h2 { font-family: var(--font-serif); font-weight: 900; line-height: 1.08; letter-spacing: .01em; color: var(--ink); }
h1 { font-size: clamp(2.2rem, 7vw, 5.2rem); }
h2 { font-size: var(--h2-size); margin-bottom: clamp(.75rem, 1.8vh, 1.45rem); }
.lead { font-size: var(--body-size); color: var(--ink-soft); line-height: 1.7; max-width: 46ch; }

.num { font-family: var(--font-num); font-weight: 900; line-height: .9; color: var(--ink); font-variant-numeric: tabular-nums; }
.count, .v, .a-stat, .slide-counter { font-variant-numeric: tabular-nums; }

.mbti-type { font-family: var(--font-num); font-weight: 800; font-size: clamp(4rem, 15vw, 10rem); letter-spacing: .04em; line-height: .9; background: linear-gradient(120deg, #07c160, #2bd47d 60%, #576b95); -webkit-background-clip: text; background-clip: text; color: transparent; }
.dims { display: flex; flex-direction: column; gap: clamp(.5rem,1.6vh,1.1rem); max-width: 560px; width: 100%; }
.dim { display: grid; grid-template-columns: clamp(34px,5vw,52px) 1fr auto; align-items: center; gap: clamp(.6rem,2vw,1.2rem); }
.dim .letter { font-family: var(--font-num); font-weight: 800; font-size: clamp(1.6rem,4vw,2.6rem); color: var(--coral); }
.dim .track { height: 8px; background: var(--line); border-radius: 6px; overflow: hidden; }
.dim .fill { height: 100%; width: 0; background: linear-gradient(90deg, #95ec69, #07c160); border-radius: 6px; transition: width 1.1s var(--ease-out-expo); }
.slide.visible .dim .fill { width: var(--w); }
.dim .label { font-size: var(--small-size); color: var(--ink-soft); white-space: nowrap; }

.emo-list { display: flex; flex-direction: column; gap: clamp(.6rem,1.8vh,1.2rem); max-width: 620px; width: 100%; }
.emo { display: grid; grid-template-columns: clamp(56px,8vw,84px) 1fr clamp(68px,8vw,96px); align-items: center; gap: clamp(.6rem,2vw,1.2rem); font-size: var(--body-size); }
.emo .track { height: 12px; background: var(--line); border-radius: 6px; overflow: hidden; }
.emo .fill { height: 100%; width: 0; border-radius: 6px; transition: width 1.2s var(--ease-out-expo); }
.slide.visible .emo .fill { width: var(--w); }
.emo .v { font-family: var(--font-num); font-weight: 800; text-align: right; color: var(--ink-soft); font-variant-numeric: tabular-nums; white-space: nowrap; }

.terms { display: flex; flex-wrap: wrap; gap: clamp(.5rem,1.5vw,1rem); max-width: 760px; align-items: center; }
.term { border: 2px solid var(--ink); border-radius: 999px; padding: clamp(.4rem,1.2vh,.8rem) clamp(.9rem,2.2vw,1.5rem); background: var(--card); color: var(--ink); display: flex; align-items: baseline; gap: .5rem; box-shadow: 3px 3px 0 var(--coral); transition: transform .25s var(--ease-out-expo), box-shadow .25s ease; }
.term:hover { transform: translateY(-2px); }
.term .c { font-family: var(--font-num); font-weight: 900; color: var(--coral); font-size: 1.1em; }
.term.lg { font-size: clamp(1.1rem,2.6vw,1.7rem); }
.term.md { font-size: clamp(.95rem,2vw,1.3rem); box-shadow: 3px 3px 0 var(--teal); } .term.md .c { color: var(--teal); }
.term.sm { font-size: clamp(.8rem,1.6vw,1rem); box-shadow: 2px 2px 0 var(--sun); border-color: var(--ink-soft); } .term.sm .c { color: var(--tangerine); }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(1.5rem,5vw,4rem); max-width: 900px; }
@media (max-width: 720px) { .two-col { grid-template-columns: 1fr; } }
.rank { display: flex; flex-direction: column; gap: clamp(.45rem,1.4vh,.9rem); }
.rank .row { display: grid; grid-template-columns: 1fr auto; gap: .5rem; align-items: center; }
.rank .nm { font-size: var(--body-size); }
.rank .track { grid-column: 1 / -1; height: 7px; background: var(--line); border-radius: 6px; overflow: hidden; }
.rank .fill { height: 100%; width: 0; background: var(--coral); border-radius: 6px; transition: width 1s var(--ease-out-expo); }
.slide.visible .rank .fill { width: var(--w); }
.rank .v { font-family: var(--font-num); font-weight: 900; color: var(--ink-soft); }
.col-h { font-size: var(--small-size); letter-spacing: .18em; text-transform: uppercase; font-weight: 700; color: var(--teal); margin-bottom: clamp(.6rem,1.6vh,1.1rem); }

.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.7rem,1.8vw,1.25rem); max-width: 1000px; width: 100%; align-items: stretch; }
@media (max-width: 820px) { .cards { grid-template-columns: 1fr; } }
.card-follow { border-radius: 12px; padding: clamp(.9rem,2vw,1.35rem); background: var(--card); border: 1px solid var(--line); box-shadow: 0 2px 10px rgba(0,0,0,.04); display: flex; flex-direction: column; gap: .7rem; min-width: 0; transition: transform .25s var(--ease-out-expo), box-shadow .25s ease; }
.card-follow:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0,0,0,.08); }
.card-follow .cf-head { display: flex; justify-content: space-between; align-items: center; gap: .6rem; min-width: 0; }
.card-follow .who { font-weight: 700; font-size: clamp(.95rem,1.6vw,1.18rem); color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.card-follow .quote { font-size: clamp(12.5px,1.1vw,14.5px); color: var(--ink-soft); line-height: 1.6; flex: 1; background: var(--paper-2); border-radius: 8px; padding: .65rem .8rem; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; word-break: break-word; }
.tags { display: flex; flex-wrap: wrap; gap: .4rem; }
.tag { font-size: 12px; padding: .18rem .55rem; border-radius: 5px; background: rgba(7,193,96,.1); color: var(--coral); font-weight: 600; }
.tag.neg { background: rgba(250,81,81,.12); color: var(--berry); }
.tag.sand { background: rgba(250,157,59,.14); color: var(--tangerine); }
.score { font-family: var(--font-num); font-weight: 800; color: var(--coral); background: rgba(7,193,96,.1); padding: .16rem .55rem; border-radius: 6px; font-size: clamp(.85rem,1.2vw,1rem); flex: 0 0 auto; font-variant-numeric: tabular-nums; }

.btn-row { display: flex; gap: clamp(.6rem,1.6vw,1rem); flex-wrap: wrap; margin-top: clamp(1rem,2.6vh,1.8rem); }
.btn { text-decoration: none; padding: clamp(.58rem,1.3vh,.82rem) clamp(1rem,2.2vw,1.5rem); border-radius: 8px; font-weight: 600; font-size: var(--body-size); display: inline-flex; align-items: center; gap: .45rem; transition: transform .2s ease, filter .2s ease, border-color .2s ease; cursor: pointer; }
.btn:hover { transform: translateY(-2px); }
.btn.solid { background: var(--coral); color: #fff; border: none; box-shadow: 0 6px 18px rgba(7,193,96,.26); }
.btn.solid:hover { filter: brightness(1.05); }
.btn.ghost { border: 1px solid var(--line); background: var(--card); color: var(--ink); box-shadow: 0 2px 8px rgba(0,0,0,.04); }
.btn.ghost:hover { border-color: var(--coral); color: var(--coral); }

.year-badge { display: inline-flex; align-items: center; gap: .4rem; padding: .26rem .8rem; border-radius: 6px; background: rgba(7,193,96,.12); color: var(--coral); font-family: var(--font-num); font-weight: 700; font-size: var(--small-size); letter-spacing: .1em; margin-bottom: clamp(.6rem, 1.5vh, 1rem); }
.fun-strip { display: flex; flex-wrap: wrap; gap: clamp(.45rem, 1.2vw, .8rem); margin-top: clamp(1rem, 2.5vh, 1.6rem); max-width: 960px; }
.media-pill { display: inline-flex; align-items: baseline; gap: .38rem; padding: .42rem .85rem; border-radius: 8px; background: var(--card); border: 1px solid var(--line); box-shadow: 0 2px 8px rgba(0,0,0,.03); font-size: var(--small-size); color: var(--ink-soft); transition: transform .25s var(--ease-out-expo), box-shadow .25s ease; }
.media-pill:hover { transform: translateY(-2px); box-shadow: 0 6px 16px rgba(0,0,0,.07); }
.media-pill b { font-family: var(--font-num); font-weight: 800; color: var(--ink); font-size: 1.12em; }
.media-pill.accent { background: var(--wx-bubble); border-color: transparent; color: var(--wx-bubble-ink); }
.media-pill.accent b { color: var(--wx-bubble-ink); }

.moments-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: clamp(.65rem, 1.8vw, 1.15rem); max-width: 980px; width: 100%; }
@media (max-width: 720px) { .moments-grid { grid-template-columns: 1fr; } }
.moment-card { border-radius: 12px; padding: clamp(.85rem, 2vw, 1.3rem); background: var(--card); border: 1px solid var(--line); box-shadow: 0 2px 10px rgba(0,0,0,.04); transition: transform .3s var(--ease-out-expo), box-shadow .3s ease; }
.moment-card:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0,0,0,.08); }
.moment-card .m-tag { display: inline-block; font-size: 12px; color: var(--coral); background: rgba(7,193,96,.1); padding: 2px 8px; border-radius: 5px; font-weight: 600; margin-bottom: .45rem; }
.moment-card .m-val { font-family: var(--font-serif); font-weight: 800; font-size: clamp(1.08rem, 2.3vw, 1.55rem); color: var(--ink); line-height: 1.25; }
.moment-card .m-val .hi { color: var(--coral); font-family: var(--font-num); }
.moment-card .m-sub { font-size: var(--small-size); color: var(--ink-soft); margin-top: .38rem; line-height: 1.5; }

/* Clean WeUI white card wrapper for charts */
.chart-wrap { max-width: 960px; width: 100%; margin-top: clamp(.45rem, 1.3vh, .95rem); background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: clamp(.85rem, 1.8vw, 1.35rem); box-shadow: 0 2px 10px rgba(0,0,0,.04); }
.bar-chart { display: flex; align-items: flex-end; gap: clamp(6px, 1.4vw, 18px); height: clamp(125px, 26vh, 200px); padding: 1.4rem .4rem .2rem; border-bottom: 1px solid var(--line); }
.bar-col { flex: 1; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; position: relative; min-width: 0; }
.bar-fill { width: 100%; max-width: 48px; height: var(--h); border-radius: 6px 6px 2px 2px; background: linear-gradient(180deg, #95ec69, #07c160); transform-origin: bottom; transform: scaleY(0); transition: height .45s var(--ease-out-expo), filter .18s ease, opacity .18s ease; cursor: pointer; }
.slide.visible .bar-fill { animation: barRise .8s var(--ease-out-expo) var(--d, 0s) forwards; }
@keyframes barRise { from { transform: scaleY(0); } to { transform: scaleY(1); } }
.bar-fill:hover { filter: brightness(1.07); }
.bar-fill.peak { background: linear-gradient(180deg, #07c160, #05964a); box-shadow: 0 4px 14px rgba(7,193,96,.28); }
.bar-val { font-family: var(--font-num); font-size: clamp(10px, .9vw, 12px); font-weight: 700; color: var(--ink-soft); margin-bottom: 4px; opacity: 0; transform: translateY(4px); transition: all .25s ease; pointer-events: none; white-space: nowrap; }
.bar-col:hover .bar-val, .bar-col.is-peak .bar-val { opacity: 1; transform: translateY(0); }
.bar-lbl { font-size: clamp(10px, .95vw, 12px); color: var(--ink-faint); margin-top: 6px; font-family: var(--font-num); }
.bar-col.is-peak .bar-lbl { color: var(--coral); font-weight: 800; }
.chart-legend { display: flex; flex-wrap: wrap; gap: .75rem 1rem; margin-top: clamp(.5rem, 1.3vh, .85rem); align-items: center; font-size: var(--small-size); color: var(--ink-soft); }
.legend-dot { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: middle; }

.friends-layout { display: grid; grid-template-columns: 1.15fr 1fr; gap: clamp(.9rem, 2.4vw, 1.6rem); max-width: 980px; width: 100%; align-items: stretch; }
@media (max-width: 780px) { .friends-layout { grid-template-columns: 1fr; } }
.hero-friend { border-radius: 12px; padding: clamp(1.1rem, 2.6vw, 1.7rem); background: var(--card); border: 1px solid var(--line); box-shadow: 0 4px 16px rgba(0,0,0,.05); display: flex; flex-direction: column; justify-content: space-between; gap: .8rem; position: relative; overflow: hidden; transition: transform .25s var(--ease-out-expo), box-shadow .25s ease; }
.hero-friend:hover { transform: translateY(-2px); box-shadow: 0 10px 24px rgba(0,0,0,.08); }
.hero-friend::after { content: "TOP 1"; position: absolute; right: 1rem; top: .7rem; font-family: var(--font-num); font-weight: 800; font-size: clamp(1.6rem, 3.6vw, 2.5rem); color: rgba(7,193,96,.12); pointer-events: none; }
.hero-friend .hf-name { font-family: var(--font-serif); font-weight: 800; font-size: clamp(1.4rem, 3.2vw, 2.15rem); color: var(--ink); }
.hero-friend .hf-num { font-family: var(--font-num); font-weight: 800; font-size: clamp(2rem, 4.6vw, 3.1rem); color: var(--coral); line-height: 1; }
.ratio-bar { display: flex; height: 9px; border-radius: 999px; overflow: hidden; background: var(--line); margin: .4rem 0; }
.ratio-bar .me { background: var(--coral); width: 0; transition: width 1s var(--ease-out-expo) .25s; }
.ratio-bar .ta { background: var(--teal); width: 0; transition: width 1s var(--ease-out-expo) .25s; }
.slide.visible .ratio-bar .me, .slide.visible .ratio-bar .ta { width: var(--w); }
.ratio-meta { display: flex; justify-content: space-between; font-size: var(--small-size); color: var(--ink-soft); }
.award-list { display: grid; grid-template-columns: 1fr; gap: clamp(.55rem, 1.3vh, .85rem); }
.award-card { border-radius: 10px; padding: clamp(.72rem, 1.6vw, 1.02rem); background: var(--card); border: 1px solid var(--line); display: flex; justify-content: space-between; align-items: center; gap: .8rem; transition: transform .25s var(--ease-out-expo), box-shadow .25s ease; }
.award-card:hover { transform: translateX(4px); box-shadow: 0 4px 14px rgba(0,0,0,.06); }
.award-card .a-role { font-size: var(--small-size); color: var(--teal); font-weight: 600; }
.award-card .a-name { font-family: var(--font-serif); font-weight: 700; font-size: clamp(.98rem, 1.7vw, 1.18rem); color: var(--ink); margin-top: .12rem; }
.award-card .a-stat { font-family: var(--font-num); font-weight: 800; font-size: clamp(.98rem, 1.9vw, 1.3rem); color: var(--coral); white-space: nowrap; text-align: right; }
.award-card .a-stat small { display: block; font-family: var(--font-sans); font-size: 11px; font-weight: 500; color: var(--ink-faint); }

/* Relationship Change Trajectories Slide */
.trend-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.6rem, 1.5vw, 1rem); max-width: 1020px; width: 100%; }
@media (max-width: 900px) { .trend-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 580px) { .trend-grid { grid-template-columns: 1fr; } }
.trend-card { border-radius: 12px; padding: clamp(.78rem, 1.6vw, 1.08rem); background: var(--card); border: 1px solid var(--line); box-shadow: 0 2px 10px rgba(0,0,0,.04); display: flex; flex-direction: column; gap: .6rem; transition: transform .22s var(--ease-out-expo), box-shadow .22s ease; }
.trend-card:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0,0,0,.08); }
.trend-head { display: flex; align-items: center; justify-content: space-between; gap: .5rem; min-width: 0; }
.trend-who { display: flex; align-items: center; gap: .55rem; min-width: 0; }
.trend-nm { font-weight: 700; font-size: clamp(.9rem, 1.25vw, 1.02rem); color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.trend-badge { font-size: 11px; font-weight: 700; padding: 2px 7px; border-radius: 5px; white-space: nowrap; flex: 0 0 auto; }
.tb-steady { background: rgba(7,193,96,.12); color: var(--coral); }
.tb-rising { background: var(--wx-bubble); color: var(--wx-bubble-ink); }
.tb-reconn { background: rgba(87,107,149,.13); color: var(--teal); }
.tb-cool { background: var(--paper); color: var(--ink-soft); }
.spark-wrap { background: var(--paper-2); border-radius: 8px; padding: .42rem .55rem .28rem; }
.spark-svg { width: 100%; height: 34px; display: block; }
.spark-axis { display: flex; justify-content: space-between; font-size: 10px; color: var(--ink-faint); font-family: var(--font-num); margin-top: 2px; }
.trend-sub { font-size: 12px; color: var(--ink-soft); line-height: 1.45; }

.persona-wrap { perspective: 1100px; max-width: 820px; width: 100%; }
.persona-card { max-width: 820px; border-radius: 16px; padding: clamp(1.4rem, 3.2vw, 2.3rem); background: var(--card); border: 1px solid var(--line); box-shadow: 0 12px 36px rgba(0,0,0,.07); position: relative; overflow: hidden; transform-style: preserve-3d; will-change: transform; transition: transform .35s var(--ease-out-expo), box-shadow .35s ease; }
.persona-card:hover { transform: translateY(-4px); box-shadow: 0 18px 44px rgba(7,193,96,.13); }
.persona-head { display: flex; align-items: center; gap: 1rem; margin-bottom: .75rem; }
.persona-title { font-family: var(--font-serif); font-weight: 800; font-size: clamp(1.7rem, 4.4vw, 3rem); color: var(--ink); line-height: 1.15; }
.persona-quote { font-size: clamp(.95rem, 1.7vw, 1.18rem); color: var(--wx-bubble-ink); background: var(--wx-bubble); line-height: 1.7; margin: clamp(.9rem, 2vh, 1.35rem) 0; padding: .85rem 1.15rem; border-radius: 8px; }
.stamp-row { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: .8rem; }
.stamp { display: inline-block; padding: .28rem .75rem; border-radius: 6px; border: 1px solid rgba(7,193,96,.28); color: var(--coral); font-weight: 600; font-size: var(--small-size); background: rgba(7,193,96,.08); }
.stamp:nth-child(even) { border-color: rgba(87,107,149,.28); color: var(--teal); background: rgba(87,107,149,.08); }

/* Authentic WeChat Rounded-Square Avatars */
.av { display: inline-grid; place-items: center; border-radius: 7px; overflow: hidden; flex: 0 0 auto; background: #dff5e7; border: 1px solid var(--line); box-shadow: 0 2px 6px rgba(0,0,0,.08); position: relative; }
.av img { width: 100%; height: 100%; object-fit: cover; display: block; }
.av .av-fallback { width: 100%; height: 100%; display: grid; place-items: center; font-weight: 800; color: var(--coral); font-size: .46em; }
.av-hero { width: clamp(62px, 6.5vw, 78px); height: clamp(62px, 6.5vw, 78px); font-size: 2.1rem; border-radius: 12px; border: 2px solid var(--coral); box-shadow: 0 6px 18px rgba(7,193,96,.2); }
.av-lg { width: clamp(46px, 4.8vw, 56px); height: clamp(46px, 4.8vw, 56px); font-size: 1.5rem; border-radius: 9px; }
.av-md { width: clamp(36px, 3.6vw, 42px); height: clamp(36px, 3.6vw, 42px); font-size: 1.2rem; border-radius: 7px; }
.av-sm { width: 28px; height: 28px; font-size: .92rem; border-radius: 5px; }
.rank-name-wrap { display: inline-flex; align-items: center; gap: .55rem; min-width: 0; }
.rank-name-wrap .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.award-left { display: flex; align-items: center; gap: .75rem; min-width: 0; }
.moment-head { display: flex; align-items: center; justify-content: space-between; gap: .6rem; }

/* 365-day WeChat Green Calendar Heatmap (3-state: active / zero / uncovered, pure scale hover) */
.heatmap-card { max-width: 980px; width: 100%; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: clamp(.85rem, 2vw, 1.35rem); box-shadow: 0 2px 10px rgba(0,0,0,.04); }
.hm-scroll { overflow-x: auto; padding: 4px 2px 6px; }
.hm-grid { display: grid; grid-template-rows: repeat(7, 1fr); grid-auto-flow: column; grid-auto-columns: minmax(10px, 1fr); gap: 3px; min-width: 680px; }
.hm-cell { aspect-ratio: 1; border-radius: 3px; background: var(--hm-0); opacity: 0; position: relative; cursor: pointer; transition: transform .16s cubic-bezier(0.2, 0.8, 0.2, 1), filter .16s ease; }
.slide.visible .hm-cell { animation: hmPop .42s var(--ease-out-expo) var(--hd, 0s) forwards; }
@keyframes hmPop { from { opacity: 0; scale: .65; } to { opacity: 1; scale: 1; } }
.hm-cell.l1 { background: var(--hm-1); }
.hm-cell.l2 { background: var(--hm-2); }
.hm-cell.l3 { background: var(--hm-3); }
.hm-cell.l4 { background: var(--hm-4); }
.hm-cell.hm-future { background: transparent; border: 1px dashed var(--line); cursor: default; }
.hm-cell:not(.hm-future):hover { transform: scale(1.36); filter: brightness(1.06); z-index: 4; }
.hm-cell.active { transform: scale(1.36); filter: brightness(1.08); z-index: 5; }
.hm-foot { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: .6rem; margin-top: .55rem; min-height: 24px; font-size: var(--small-size); color: var(--ink-soft); }
#hmHoverInfo { font-family: var(--font-num); font-weight: 600; color: var(--ink); transition: opacity .15s ease; }
.hm-scale { display: inline-flex; align-items: center; gap: 4px; }
.hm-scale i { display: inline-block; width: 11px; height: 11px; border-radius: 2.5px; }
.hm-scale i.uncov { background: transparent; border: 1px dashed var(--ink-faint); }
.fest-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: clamp(.5rem, 1.4vw, .9rem); max-width: 980px; margin-top: clamp(.75rem, 2vh, 1.15rem); }
@media (max-width: 820px) { .fest-row { grid-template-columns: repeat(2, 1fr); } }
.fest-card { border-radius: 10px; padding: clamp(.6rem, 1.4vw, .9rem); background: var(--card); border: 1px solid var(--line); display: flex; flex-direction: column; gap: .35rem; transition: transform .25s var(--ease-out-expo); }
.fest-card:hover { transform: translateY(-2px); }
.fest-top { display: flex; justify-content: space-between; align-items: center; font-size: var(--small-size); }
.fest-tag { font-weight: 700; color: var(--coral); }
.fest-cnt { font-family: var(--font-num); font-weight: 800; color: var(--ink); }
.fest-who { display: flex; align-items: center; gap: .45rem; font-size: var(--small-size); color: var(--ink-soft); }
.fest-who span.w { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* Unified Seasons SVG Chart + 4-Season Cards */
.season-svg-box { width: 100%; position: relative; }
.season-svg { width: 100%; height: clamp(155px, 26vh, 215px); display: block; overflow: visible; }
.season-bar { transform-box: fill-box; transform-origin: bottom; transform: scaleY(0); transition: opacity .18s ease, filter .18s ease; cursor: pointer; }
.slide.visible .season-bar { animation: barRise .8s var(--ease-out-expo) var(--d, 0s) forwards; }
.season-bar:hover { filter: brightness(1.08); opacity: .95; }
.spline-path { fill: none; stroke: var(--coral); stroke-width: 2.5; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1600; stroke-dashoffset: 1600; transition: stroke-dashoffset 1.5s var(--ease-out-expo) .2s; pointer-events: none; }
.slide.visible .spline-path { stroke-dashoffset: 0; }
.spline-area { opacity: 0; transition: opacity .9s ease .45s; pointer-events: none; }
.slide.visible .spline-area { opacity: 1; }
.peak-dot { fill: var(--berry); stroke: var(--card); stroke-width: 2.5; }
.peak-ring { fill: none; stroke: var(--berry); stroke-width: 1.8; opacity: 0; transform-box: fill-box; transform-origin: center; }
.slide.visible .peak-ring { animation: pulseRing 2.2s ease-out infinite; }
@keyframes pulseRing { 0% { transform: scale(.8); opacity: .75; } 100% { transform: scale(2.4); opacity: 0; } }
.season-quarters { display: grid; grid-template-columns: repeat(4, 1fr); gap: clamp(.45rem, 1.2vw, .85rem); margin-top: clamp(.7rem, 1.8vh, 1.1rem); max-width: 960px; width: 100%; }
@media (max-width: 680px) { .season-quarters { grid-template-columns: repeat(2, 1fr); } }
.sq-card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: clamp(.55rem, 1.2vw, .85rem); display: flex; flex-direction: column; gap: 2px; }
.sq-card.best { border-color: rgba(7,193,96,.45); background: rgba(7,193,96,.06); }
.sq-name { font-size: var(--small-size); color: var(--ink-soft); font-weight: 600; }
.sq-val { font-family: var(--font-num); font-weight: 800; font-size: clamp(1rem, 2vw, 1.35rem); color: var(--ink); }
.sq-card.best .sq-val { color: var(--coral); }
.sq-pct { font-size: 11px; color: var(--ink-faint); }

/* Weekly Rhythm Slide */
.weekly-cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.55rem, 1.4vw, .95rem); max-width: 960px; width: 100%; margin-top: clamp(.7rem, 1.8vh, 1.15rem); }
@media (max-width: 720px) { .weekly-cards { grid-template-columns: 1fr; } }
.wk-card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: clamp(.65rem, 1.5vw, 1rem); }
.wk-k { font-size: var(--small-size); color: var(--ink-faint); font-weight: 600; }
.wk-v { font-family: var(--font-num); font-weight: 800; font-size: clamp(1.1rem, 2.2vw, 1.5rem); color: var(--ink); margin-top: 3px; }
.wk-v.green { color: var(--coral); }
.wk-v.orange { color: var(--tangerine); }
.wk-s { font-size: 12px; color: var(--ink-soft); margin-top: 2px; }
.bar-fill.wk-weekend { background: linear-gradient(180deg, #ffc300, #fa9d3b); }

/* Structure Bento */
.struct-grid { display: grid; grid-template-columns: 1fr 1.15fr; gap: clamp(.8rem, 2.2vw, 1.6rem); max-width: 980px; width: 100%; align-items: stretch; }
@media (max-width: 780px) { .struct-grid { grid-template-columns: 1fr; } }
.struct-card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: clamp(.9rem, 2vw, 1.45rem); box-shadow: 0 2px 10px rgba(0,0,0,.04); display: flex; flex-direction: column; justify-content: space-between; gap: .9rem; }
.donut-row { display: flex; align-items: center; gap: clamp(1rem, 2.6vw, 1.8rem); }
.donut-svg { width: clamp(120px, 16vw, 158px); height: clamp(120px, 16vw, 158px); flex: 0 0 auto; }
.donut-seg { fill: none; stroke-width: 18; stroke-linecap: butt; transition: stroke-dashoffset 1.25s var(--ease-out-expo) .15s; }
.donut-seg.anim-priv { stroke-dashoffset: var(--c, 352); }
.slide.visible .donut-seg.anim-priv { stroke-dashoffset: 0; }
.donut-seg.anim-grp { stroke-dashoffset: var(--c, 352); }
.slide.visible .donut-seg.anim-grp { stroke-dashoffset: var(--to, 0); }

/* NumberFlow-inspired vertical rolling digit reels */
.roll-num { display: inline-flex; align-items: baseline; font-variant-numeric: tabular-nums; line-height: 1.05; }
.nr-col { display: inline-block; height: 1.08em; overflow: hidden; vertical-align: bottom;
  -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 14%, #000 86%, transparent 100%);
  mask-image: linear-gradient(to bottom, transparent 0%, #000 14%, #000 86%, transparent 100%);
}
.nr-strip { display: flex; flex-direction: column; transform: translate3d(0, 0, 0); will-change: transform; }
.nr-strip span { display: block; height: 1.08em; line-height: 1.08em; text-align: center; }
.nr-sep { display: inline-block; line-height: 1.08em; }
.donut-legend { display: flex; flex-direction: column; gap: .65rem; flex: 1; }
.dl-item { display: flex; flex-direction: column; gap: 2px; }
.dl-top { display: flex; align-items: center; justify-content: space-between; font-size: var(--small-size); color: var(--ink-soft); }
.dl-val { font-family: var(--font-num); font-weight: 800; font-size: clamp(1.05rem, 2vw, 1.35rem); color: var(--ink); }
.type-list { display: flex; flex-direction: column; gap: clamp(.45rem, 1.1vh, .7rem); }
.type-row { display: grid; grid-template-columns: 62px 1fr auto; align-items: center; gap: .65rem; font-size: var(--small-size); }
.type-nm { color: var(--ink-soft); font-weight: 600; }
.type-trk { height: 9px; background: var(--line); border-radius: 99px; overflow: hidden; }
.type-fl { height: 100%; width: 0; border-radius: 99px; background: var(--coral); transition: width 1s var(--ease-out-expo) var(--td, 0s); }
.slide.visible .type-fl { width: var(--w); }
.type-val { font-family: var(--font-num); font-weight: 700; color: var(--ink); font-variant-numeric: tabular-nums; min-width: 58px; text-align: right; }
.struct-foot { display: flex; gap: 1.4rem; flex-wrap: wrap; padding-top: .7rem; border-top: 1px solid var(--line); font-size: var(--small-size); color: var(--ink-soft); }
.struct-foot b { font-family: var(--font-num); color: var(--coral); font-size: 1.15em; }

/* Interaction Almanac Slide */
.almanac-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.55rem, 1.5vw, .95rem); max-width: 980px; }
@media (max-width: 780px) { .almanac-grid { grid-template-columns: repeat(2, 1fr); } }
.alm-tile { border-radius: 10px; padding: clamp(.7rem, 1.6vw, 1.05rem); background: var(--card); border: 1px solid var(--line); box-shadow: 0 2px 8px rgba(0,0,0,.03); transition: transform .25s var(--ease-out-expo), box-shadow .25s ease; }
.alm-tile:hover { transform: translateY(-2px); box-shadow: 0 6px 18px rgba(0,0,0,.07); }
.alm-tile .a-k { font-size: var(--small-size); color: var(--ink-faint); font-weight: 600; }
.alm-tile .a-v { font-family: var(--font-num); font-weight: 800; font-size: clamp(1.35rem, 3vw, 2.05rem); color: var(--ink); line-height: 1.1; margin: .25rem 0; }
.alm-tile .a-v.coral { color: var(--coral); }
.alm-tile .a-v.teal { color: var(--teal); }
.alm-tile .a-v.berry { color: var(--berry); }
.alm-tile .a-s { font-size: clamp(11px, .95vw, 13px); color: var(--ink-soft); }
.fun-awards { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.55rem, 1.5vw, .95rem); max-width: 980px; margin-top: clamp(.7rem, 1.8vh, 1.1rem); }
@media (max-width: 780px) { .fun-awards { grid-template-columns: 1fr; } }

/* Bidirectional TOP 10 Phrases Mirror */
.phrase-mirror { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(.9rem, 2.4vw, 1.8rem); max-width: 1020px; width: 100%; }
@media (max-width: 780px) { .phrase-mirror { grid-template-columns: 1fr; } }
.pm-col { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: clamp(.75rem, 1.7vw, 1.15rem); box-shadow: 0 2px 10px rgba(0,0,0,.04); }
.pm-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: clamp(.35rem, 1vh, .65rem); padding-bottom: .45rem; border-bottom: 1px solid var(--line); }
.pm-title { font-size: var(--small-size); font-weight: 700; color: var(--coral); }
.pm-col.inbound .pm-title { color: var(--teal); }
.pm-sub { font-size: 11px; color: var(--ink-faint); }
.pm-list { display: flex; flex-direction: column; }
.pm-row { display: grid; grid-template-columns: 26px 1fr 56px auto; align-items: center; gap: .55rem; padding: clamp(4px, .58vh, 7px) .25rem; border-bottom: 1px solid var(--line); transition: background .18s ease; }
.pm-row:last-child { border-bottom: none; }
.pm-row:hover { background: var(--paper-2); border-radius: 6px; }
.pm-rk { font-family: var(--font-num); font-weight: 800; font-size: 12px; color: var(--ink-faint); font-variant-numeric: tabular-nums; text-align: center; }
.pm-row.top3 .pm-rk { color: var(--coral); }
.pm-col.inbound .pm-row.top3 .pm-rk { color: var(--teal); }
.pm-txt { font-size: clamp(12px, 1.1vw, 14.5px); color: var(--ink); font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pm-row.top3 .pm-txt { font-weight: 700; }
.pm-bar-trk { display: block; height: 5px; background: var(--line); border-radius: 99px; overflow: hidden; }
.pm-bar-fl { display: block; height: 100%; width: 0; background: var(--coral); border-radius: 99px; transition: width .95s var(--ease-out-expo) var(--pd, 0s); }
.pm-col.inbound .pm-bar-fl { background: var(--teal); }
.slide.visible .pm-bar-fl { width: var(--w); }
.pm-cnt { font-family: var(--font-num); font-weight: 700; font-size: clamp(11px, .95vw, 13px); color: var(--ink-soft); font-variant-numeric: tabular-nums; min-width: 44px; text-align: right; }

/* Top Friends' Favorite Phrases: Uniform WeChat 6px bubble pills with full readable wrapping */
.fp-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: clamp(.55rem, 1.4vw, .95rem); max-width: 1040px; width: 100%; }
@media (max-width: 900px) { .fp-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 580px) { .fp-grid { grid-template-columns: 1fr; } }
.fp-card { border-radius: 10px; overflow: hidden; background: var(--chat-bg); border: 1px solid var(--line); box-shadow: 0 2px 10px rgba(0,0,0,.04); display: flex; flex-direction: column; transition: transform .22s var(--ease-out-expo), box-shadow .22s ease; }
.fp-card:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0,0,0,.08); }
.fp-head { display: flex; align-items: center; justify-content: space-between; gap: .5rem; padding: .5rem .75rem; background: var(--card); border-bottom: 1px solid var(--line); }
.fp-who { display: flex; align-items: center; gap: .52rem; min-width: 0; }
.fp-name { font-weight: 700; font-size: clamp(.86rem, 1.2vw, .98rem); color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fp-meta { font-family: var(--font-num); font-size: 11px; color: var(--ink-faint); white-space: nowrap; }
.fp-body { padding: .65rem .75rem .75rem; }
.fp-pills { display: flex; flex-wrap: wrap; gap: .42rem; }
.fp-pill { display: inline-flex; align-items: baseline; flex-wrap: wrap; gap: .28rem; padding: .3rem .62rem; border-radius: 6px; background: var(--card); border: 1px solid var(--line); font-size: clamp(11.5px, .98vw, 13px); color: var(--ink); max-width: 100%; transition: transform .16s ease, box-shadow .16s ease; }
.fp-pill:hover { transform: translateY(-1px); box-shadow: 0 2px 6px rgba(0,0,0,.06); }
.fp-pill.first { background: var(--wx-bubble); border-color: transparent; color: var(--wx-bubble-ink); font-weight: 600; }
.fp-pill span.t { word-break: break-word; line-height: 1.35; }
.fp-pill b { font-family: var(--font-num); font-size: .86em; color: var(--coral); font-variant-numeric: tabular-nums; flex: 0 0 auto; }
.fp-pill.first b { color: var(--wx-bubble-ink); opacity: .78; }

/* WeChat Native Micro-Widgets inside Interaction Almanac */
.alm-head-row { display: flex; align-items: center; justify-content: space-between; gap: .4rem; }
.wx-mini-revoke { display: inline-block; font-size: 10.5px; color: var(--ink-faint); background: var(--paper); padding: 1px 6px; border-radius: 4px; }
.wx-voice-chip { display: inline-flex; align-items: center; gap: 4px; background: var(--wx-bubble); color: var(--wx-bubble-ink); padding: 2px 7px; border-radius: 5px; font-size: 11px; font-family: var(--font-num); font-weight: 700; }
.wx-rp-chip { display: inline-flex; align-items: center; gap: 3px; background: rgba(250,157,59,.16); color: #e07a16; padding: 2px 6px; border-radius: 5px; font-size: 11px; font-weight: 700; }
.wx-blue-chip { display: inline-flex; align-items: center; gap: 3px; background: rgba(87,107,149,.13); color: var(--teal); padding: 2px 6px; border-radius: 5px; font-size: 11px; font-weight: 700; }
.wx-green-chip { display: inline-flex; align-items: center; gap: 3px; background: rgba(7,193,96,.12); color: var(--coral); padding: 2px 6px; border-radius: 5px; font-size: 11px; font-weight: 700; }

/* Bookend Closing Grid */
.farewell-grid { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(1rem, 2.6vw, 1.8rem); max-width: 980px; width: 100%; align-items: stretch; }
@media (max-width: 820px) { .farewell-grid { grid-template-columns: 1fr; } }
.fw-card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: clamp(1.1rem, 2.4vw, 1.7rem); box-shadow: 0 2px 10px rgba(0,0,0,.04); display: flex; flex-direction: column; justify-content: space-between; gap: 1rem; }
.fw-user { display: flex; align-items: center; gap: .85rem; }
.fw-user-t { font-weight: 800; font-size: clamp(1.05rem, 1.8vw, 1.3rem); color: var(--ink); }
.fw-user-s { font-size: var(--small-size); color: var(--ink-faint); margin-top: 2px; }
.fw-metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: .55rem; }
.fw-m { background: var(--paper-2); border-radius: 8px; padding: .65rem .7rem; }
.fw-m-v { font-family: var(--font-num); font-weight: 800; font-size: clamp(1.05rem, 2vw, 1.4rem); color: var(--coral); font-variant-numeric: tabular-nums; }
.fw-m-k { font-size: 11px; color: var(--ink-soft); margin-top: 2px; }

/* WeChat Native Chat-List Style for Relationship Slide */
.wx-list-card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,.04); }
.wx-list-hdr { display: flex; justify-content: space-between; align-items: center; gap: .5rem; padding: .6rem .95rem; background: var(--paper-2); border-bottom: 1px solid var(--line); font-size: var(--small-size); font-weight: 700; color: var(--ink); }
.wx-list-hdr span.sub { font-size: 11px; font-weight: 500; color: var(--ink-faint); text-align: right; }
.wx-list-row { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: .75rem; padding: .62rem .95rem; border-bottom: 1px solid var(--line); transition: background .16s ease; }
.wx-list-row:last-child { border-bottom: none; }
.wx-list-row.clickable { cursor: pointer; }
.wx-list-row.clickable:hover { background: var(--paper-2); }
.wx-av-box { position: relative; display: inline-flex; }
.wx-red-dot { position: absolute; top: -5px; right: -5px; min-width: 16px; height: 16px; padding: 0 4px; border-radius: 99px; background: var(--berry); color: #fff; font-family: var(--font-num); font-size: 10px; font-weight: 800; display: grid; place-items: center; line-height: 1; border: 1.5px solid var(--card); }
.wx-list-mid { min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.wx-list-nm-row { display: flex; align-items: baseline; justify-content: space-between; gap: .45rem; min-width: 0; }
.wx-list-nm { font-size: clamp(13px, 1.15vw, 15px); font-weight: 600; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wx-list-sub { font-size: 11px; color: var(--ink-faint); white-space: nowrap; flex: 0 0 auto; }
.wx-list-bar { height: 4px; background: var(--line); border-radius: 99px; overflow: hidden; }
.wx-list-fl { height: 100%; width: 0; background: var(--coral); border-radius: 99px; transition: width .95s var(--ease-out-expo) .15s; }
.wx-list-fl.grp { background: var(--teal); }
.slide.visible .wx-list-fl { width: var(--w); }
.wx-list-cnt { font-family: var(--font-num); font-weight: 800; font-size: clamp(12px, 1.05vw, 14px); color: var(--ink-soft); font-variant-numeric: tabular-nums; white-space: nowrap; text-align: right; }
.wx-list-cnt small { display: block; font-family: var(--font-sans); font-size: 10.5px; font-weight: 500; color: var(--ink-faint); }
[data-friend-id] { cursor: pointer; }
[data-friend-id]:focus-visible, .theme-btn:focus-visible, .seg-btn:focus-visible, .toc-item:focus-visible, .btn:focus-visible, .scroll-cue:focus-visible { outline: 2px solid var(--coral); outline-offset: 2px; }

/* WeUI Native 2-Person Friend Yearbook Modal */
/* Native <dialog> Modals (WeUI 2-Person Yearbook & Share Poster) */
dialog.wx-dialog {
  width: min(540px, calc(100vw - 24px));
  max-width: none;
  margin: auto;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--card);
  color: var(--ink);
  box-shadow: 0 22px 60px rgba(0,0,0,.22);
  overflow: hidden;
}
dialog.wx-dialog.poster-modal { width: min(760px, calc(100vw - 24px)); }
dialog.wx-dialog:modal { overscroll-behavior: contain; }
dialog.wx-dialog::backdrop {
  background: rgba(0,0,0,.46);
  backdrop-filter: blur(4px);
  overflow: hidden;
  overscroll-behavior: contain;
}
.wx-modal-top { display: flex; align-items: center; justify-content: space-between; gap: .8rem; padding: 1rem 1.2rem; background: var(--paper-2); border-bottom: 1px solid var(--line); }
.wx-modal-user { display: flex; align-items: center; gap: .8rem; min-width: 0; }
.wx-modal-name { font-weight: 800; font-size: 1.15rem; line-height: 1.25; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wx-modal-span { font-size: 12px; color: var(--ink-faint); margin-top: 2px; font-family: var(--font-num); }
.wx-modal-close { width: 30px; height: 30px; border-radius: 8px; border: 1px solid var(--line); background: var(--card); color: var(--ink-soft); font-size: 18px; line-height: 1; cursor: pointer; display: grid; place-items: center; flex: 0 0 auto; }
.wx-modal-close:hover { color: var(--ink); border-color: var(--ink-faint); }
.wx-modal-body { padding: 1.05rem 1.2rem 1.2rem; display: flex; flex-direction: column; gap: .9rem; max-height: 78vh; overflow-y: auto; }
.wx-modal-kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: .55rem; }
@media (max-width: 480px) { .wx-modal-kpis { grid-template-columns: repeat(2, 1fr); } }
.wx-mk { background: var(--paper-2); border-radius: 8px; padding: .55rem .65rem; }
.wx-mk-k { font-size: 11px; color: var(--ink-faint); }
.wx-mk-v { font-family: var(--font-num); font-weight: 800; font-size: 1.05rem; color: var(--ink); margin-top: 2px; font-variant-numeric: tabular-nums; }
.wx-mk-v.green { color: var(--coral); }
.wx-reply-strip { display: flex; flex-wrap: wrap; gap: .5rem 1.1rem; font-size: 12px; color: var(--ink-soft); background: var(--paper-2); border-radius: 8px; padding: .55rem .75rem; }
.wx-reply-strip b { font-family: var(--font-num); color: var(--ink); }
.wx-modal-sec-t { font-size: 12px; font-weight: 700; color: var(--ink-soft); margin-bottom: .38rem; }
.wx-modal-pills { display: flex; flex-wrap: wrap; gap: .38rem; }
.wx-mpill { display: inline-flex; align-items: baseline; gap: .3rem; padding: .26rem .6rem; border-radius: 6px; font-size: 12.5px; background: var(--paper-2); color: var(--ink); border: 1px solid var(--line); }
.wx-mpill.self { background: var(--wx-bubble); color: var(--wx-bubble-ink); border-color: transparent; }
.wx-mpill b { font-family: var(--font-num); font-size: .86em; opacity: .75; }

/* WeUI Share Poster (Xiaohongshu 3:4 / Moments 9:16 + Offline Promo QR) */
.poster-grid { display: grid; grid-template-columns: 270px 1fr; gap: 1.1rem; align-items: start; }
@media (max-width: 680px) { .poster-grid { grid-template-columns: 1fr; } }
.poster-preview-wrap { background: var(--paper-2); border: 1px solid var(--line); border-radius: 12px; padding: 10px; display: grid; place-items: center; }
.poster-preview-img { width: 100%; max-height: 440px; object-fit: contain; border-radius: 8px; display: block; box-shadow: 0 6px 20px rgba(0,0,0,.08); }
.poster-ctrl { display: flex; flex-direction: column; gap: .85rem; }
.poster-field { display: flex; flex-direction: column; gap: 5px; }
.poster-field label { font-size: 12px; font-weight: 700; color: var(--ink-soft); }
.poster-url-input { width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--paper-2); color: var(--ink); font-size: 12.5px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.poster-url-input:focus { outline: 2px solid var(--coral); outline-offset: 1px; }
.poster-check { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--ink); cursor: pointer; font-weight: 600; }
.poster-check input { width: 16px; height: 16px; accent-color: var(--coral); }

/* Subtle WeChat-green / gold floating sparkle easter egg on final slides */
.sparkle-layer { position: absolute; inset: 0; overflow: hidden; pointer-events: none; z-index: 0; }
.sp-dot { position: absolute; top: -18px; width: var(--sz, 7px); height: var(--sz, 7px); border-radius: 50%; background: var(--sc, #07c160); opacity: 0; }
.slide.visible .sp-dot { animation: spDrift var(--sd, 7s) linear var(--sdl, 0s) infinite; }
@keyframes spDrift {
  0% { transform: translate3d(0, 0, 0) scale(.6); opacity: 0; }
  12% { opacity: var(--so, .35); }
  85% { opacity: var(--so, .28); }
  100% { transform: translate3d(var(--sx, 18px), 102vh, 0) scale(1); opacity: 0; }
}
"""

SLIDES_JS = """
class SlideDeck {
  constructor() {
    this.deck = document.getElementById('slideDeck');
    this.slides = Array.from(document.querySelectorAll('.slide'));
    this.reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.current = 0;
    this.locked = false;
    this.tocOpen = false;
    this.inertiaTimer = null;
    this.inertiaBlocked = false;
    this.lastAbsDelta = 0;
    this.lastStepAt = 0;
    this.initDialogLightDismiss();
    this.buildDots();
    this.buildTOC();
    this.keys();
    this.wheel();
    this.touch();
    let initial = 0;
    try {
      const saved = parseInt(sessionStorage.getItem('wememo_slide_idx') || '0', 10);
      if (!isNaN(saved) && saved >= 0 && saved < this.slides.length) initial = saved;
    } catch (e) {}
    this.go(initial, true);
  }

  isModalOpen() {
    return Boolean(document.querySelector('dialog[open]'));
  }

  initDialogLightDismiss() {
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const outside = (e, dlg) => {
        const r = dlg.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      for (const dlg of document.querySelectorAll('dialog[closedby="any"]')) {
        let pressedOutside = false;
        dlg.addEventListener('pointerdown', (e) => { pressedOutside = outside(e, dlg); });
        dlg.addEventListener('pointerup', (e) => { if (pressedOutside && outside(e, dlg)) dlg.close(); });
      }
    }
  }

  countUp(slide) {
    // 1. NumberFlow-inspired vertical rolling digit reels for Hero KPIs
    slide.querySelectorAll('.roll-num').forEach((el, idx) => {
      const raw = el.dataset.target || '0';
      const num = parseFloat(raw);
      const decimals = raw.includes('.') ? (raw.split('.')[1] || '').length : 0;
      const formatted = isNaN(num) ? raw : (decimals > 0 ? num.toFixed(decimals) : Math.round(num).toLocaleString());
      if (this.reduceMotion) {
        el.textContent = formatted;
        return;
      }
      if (el.dataset.builtTarget !== formatted) {
        el.dataset.builtTarget = formatted;
        el.replaceChildren();
        for (const ch of formatted) {
          if (ch >= '0' && ch <= '9') {
            const col = document.createElement('span');
            col.className = 'nr-col';
            const strip = document.createElement('span');
            strip.className = 'nr-strip';
            strip.dataset.digit = ch;
            strip.innerHTML = '<span>0</span><span>1</span><span>2</span><span>3</span><span>4</span><span>5</span><span>6</span><span>7</span><span>8</span><span>9</span>';
            col.appendChild(strip);
            el.appendChild(col);
          } else {
            const sep = document.createElement('span');
            sep.className = 'nr-sep';
            sep.textContent = ch;
            el.appendChild(sep);
          }
        }
      }
      const strips = Array.from(el.querySelectorAll('.nr-strip'));
      strips.forEach((s) => {
        s.style.transition = 'none';
        s.style.transform = 'translate3d(0, 0%, 0)';
      });
      void el.offsetHeight;
      strips.forEach((s, di) => {
        const d = parseInt(s.dataset.digit || '0', 10);
        const delay = 80 + idx * 55 + di * 55;
        const dur = 760 + di * 65;
        s.style.transition = `transform ${dur}ms cubic-bezier(0.16, 1, 0.3, 1) ${delay}ms`;
        s.style.transform = `translate3d(0, -${d * 10}%, 0)`;
      });
    });

    // 2. Smooth eased count-up for secondary & list metrics
    slide.querySelectorAll('.count').forEach((el, idx) => {
      if (el._raf) cancelAnimationFrame(el._raf);
      const raw = el.dataset.target || '0';
      const target = parseFloat(raw);
      if (isNaN(target)) return;
      const decimals = raw.includes('.') ? (raw.split('.')[1] || '').length : 0;
      const finalTxt = decimals > 0 ? target.toFixed(decimals) : Math.round(target).toLocaleString();
      if (this.reduceMotion) {
        el.textContent = finalTxt;
        return;
      }
      const dur = 820 + Math.min(idx * 35, 320);
      const t0 = performance.now() + Math.min(idx * 22, 180);
      el.textContent = decimals > 0 ? (0).toFixed(decimals) : '0';
      const tick = (t) => {
        if (t < t0) { el._raf = requestAnimationFrame(tick); return; }
        const p = Math.min((t - t0) / dur, 1);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = target * eased;
        el.textContent = decimals > 0
          ? val.toFixed(decimals)
          : Math.round(val).toLocaleString();
        if (p < 1) el._raf = requestAnimationFrame(tick);
      };
      el._raf = requestAnimationFrame(tick);
    });
  }

  buildDots() {
    this.dotsWrap = document.getElementById('navDots');
    this.counterEl = document.getElementById('slideCounter');
    this.progressBar = document.getElementById('progressBar');
    this.dotsWrap.replaceChildren();
    this.slides.forEach((s, i) => {
      const b = document.createElement('button');
      b.setAttribute('aria-label', s.dataset.label || ('第' + (i + 1) + '屏'));
      b.addEventListener('click', () => this.go(i));
      this.dotsWrap.appendChild(b);
    });
    this.dots = Array.from(this.dotsWrap.children);
    document.querySelectorAll('[data-go-next]').forEach((btn) => {
      btn.addEventListener('click', () => this.go(this.current + 1));
    });
    document.querySelectorAll('[data-go-start]').forEach((btn) => {
      btn.addEventListener('click', () => this.go(0));
    });
    this.initTilt();
    this.initHeatmapTip();
    this.initSeasonControls();
    this.initWeeklyControls();
    this.initClockControls();
    this.initTheme();
    this.initFriendModal();
    this.initPosterExport();
    const hintBtn = document.getElementById('scrollHintBtn');
    if (hintBtn) hintBtn.addEventListener('click', () => this.go(this.current + 1));
  }

  buildTOC() {
    const btn = document.getElementById('tocToggle');
    const panel = document.getElementById('tocPanel');
    if (!btn || !panel) return;
    const groups = new Map();
    this.slides.forEach((s, i) => {
      const ch = s.dataset.chapter || '年报章节';
      if (!groups.has(ch)) groups.set(ch, []);
      groups.get(ch).push({ idx: i, label: s.dataset.label || ('第' + (i + 1) + '页') });
    });
    panel.replaceChildren();
    this.tocItems = [];
    groups.forEach((items, ch) => {
      const wrap = document.createElement('div');
      wrap.className = 'toc-group';
      const title = document.createElement('div');
      title.className = 'toc-ch';
      title.textContent = ch;
      const grid = document.createElement('div');
      grid.className = 'toc-items';
      items.forEach((it) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'toc-item';
        b.dataset.tocIdx = String(it.idx);
        b.innerHTML = `<span class="toc-idx">${String(it.idx + 1).padStart(2, '0')}</span><span>${it.label}</span>`;
        b.addEventListener('click', () => {
          this.go(it.idx);
          this.setTOC(false);
        });
        grid.appendChild(b);
        this.tocItems.push(b);
      });
      wrap.appendChild(title);
      wrap.appendChild(grid);
      panel.appendChild(wrap);
    });
    this.setTOC = (open) => {
      this.tocOpen = !!open;
      panel.classList.toggle('open', this.tocOpen);
      btn.setAttribute('aria-expanded', this.tocOpen ? 'true' : 'false');
    };
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.setTOC(!this.tocOpen);
    });
    document.addEventListener('click', (e) => {
      if (this.tocOpen && !panel.contains(e.target) && e.target !== btn) {
        this.setTOC(false);
      }
    });
  }

  initFriendModal() {
    const dataEl = document.getElementById('friendProfilesData');
    const dialog = document.getElementById('friendModal');
    const body = document.getElementById('friendModalContent');
    if (!dataEl || !dialog || !body) return;
    let profiles = {};
    try { profiles = JSON.parse(dataEl.textContent || '{}'); } catch (e) { return; }
    const escH = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const buildSpark = (arr) => {
      const vals = Array.isArray(arr) && arr.length === 12 ? arr : new Array(12).fill(0);
      const maxV = Math.max(...vals, 1);
      const w = 320, h = 42, px = 6, py = 5, pw = w - px * 2, ph = h - py * 2, step = pw / 11;
      const pts = vals.map((v, i) => [px + i * step, py + ph - (v / maxV) * ph]);
      let d = `M ${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
      for (let i = 0; i < pts.length - 1; i++) {
        const mx = ((pts[i][0] + pts[i + 1][0]) / 2).toFixed(1);
        d += ` C ${mx},${pts[i][1].toFixed(1)} ${mx},${pts[i + 1][1].toFixed(1)} ${pts[i + 1][0].toFixed(1)},${pts[i + 1][1].toFixed(1)}`;
      }
      const area = `${d} L ${pts[11][0].toFixed(1)},${(py + ph).toFixed(1)} L ${pts[0][0].toFixed(1)},${(py + ph).toFixed(1)} Z`;
      return `<div class="spark-wrap"><svg class="spark-svg" style="height:42px;" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="${area}" fill="#07c160" fill-opacity="0.14"/><path d="${d}" fill="none" stroke="#07c160" stroke-width="2" stroke-linecap="round"/></svg><div class="spark-axis"><span>1月</span><span>4月</span><span>7月</span><span>10月</span><span>12月</span></div></div>`;
    };
    const openModal = (fid) => {
      const p = profiles[fid];
      if (!p) return;
      const tot = p.total || 1;
      const sp = (p.self_count / tot * 100).toFixed(1);
      const op = (100 - parseFloat(sp)).toFixed(1);
      const initTot = (p.self_initiated || 0) + (p.other_initiated || 0);
      const initTxt = initTot > 0
        ? (p.self_initiated >= p.other_initiated
          ? `你更常先开口（你 ${p.self_initiated} 次 · TA ${p.other_initiated} 次）`
          : `TA 更常先找你（TA ${p.other_initiated} 次 · 你 ${p.self_initiated} 次）`)
        : '';
      const avHtml = p.avatar && String(p.avatar).startsWith('data:image/')
        ? `<span class="av av-lg"><img src="${escH(p.avatar)}" alt="${escH(p.name)}" /></span>`
        : `<span class="av av-lg"><span class="av-fallback">${escH((p.name || '?')[0])}</span></span>`;
      const otherPh = (p.other_phrases || []).map(x => `<span class="wx-mpill">${escH(x.text)} <b>×${x.count}</b></span>`).join('') || '<span class="wx-mpill">暂无高频短句</span>';
      const selfPh = (p.self_phrases || []).map(x => `<span class="wx-mpill self">${escH(x.text)} <b>×${x.count}</b></span>`).join('') || '<span class="wx-mpill self">暂无高频短句</span>';
      const myRep = p.my_reply_min != null ? `${p.my_reply_min} min` : '--';
      const theirRep = p.their_reply_min != null ? `${p.their_reply_min} min` : '--';
      const streakStr = p.longest_streak ? `${p.longest_streak} 天` : '--';
      body.innerHTML = `
        <div class="wx-modal-top">
          <div class="wx-modal-user">
            ${avHtml}
            <div style="min-width:0;">
              <h1 class="wx-modal-name">${escH(p.name)}</h1>
              <div class="wx-modal-span">${escH(p.first_date || '')} ~ ${escH(p.last_date || '')}</div>
            </div>
          </div>
          <form method="dialog"><button type="submit" class="wx-modal-close" aria-label="关闭" autofocus>×</button></form>
        </div>
        <div class="wx-modal-body">
          <div class="wx-modal-kpis">
            <div class="wx-mk"><div class="wx-mk-k">总互动</div><div class="wx-mk-v green">${(p.total || 0).toLocaleString()}</div></div>
            <div class="wx-mk"><div class="wx-mk-k">陪伴天数</div><div class="wx-mk-v">${p.days || 0} 天</div></div>
            <div class="wx-mk"><div class="wx-mk-k">最长连续</div><div class="wx-mk-v">${escH(streakStr)}</div></div>
            <div class="wx-mk"><div class="wx-mk-k">常聊时段</div><div class="wx-mk-v">${escH(p.peak_hour || '--')}</div></div>
          </div>
          <div class="wx-reply-strip">
            <span>我回 TA 中位 <b>${escH(myRep)}</b></span>
            <span>TA 回我中位 <b>${escH(theirRep)}</b></span>
            <span>占全部私聊 <b>${p.share_pct}%</b></span>
          </div>
          <div>
            <div class="wx-modal-sec-t">全年 12 个月互动轨迹</div>
            ${buildSpark(p.monthly)}
          </div>
          <div>
            <div class="wx-modal-sec-t">消息收发比</div>
            <div class="ratio-bar"><div class="me" style="width:${sp}%"></div><div class="ta" style="width:${op}%"></div></div>
            <div class="ratio-meta"><span>我发 ${(p.self_count || 0).toLocaleString()} (${sp}%)</span><span>TA发 ${(p.other_count || 0).toLocaleString()} (${op}%)</span></div>
            ${initTxt ? `<div style="font-size:12px;color:var(--ink-soft);margin-top:.35rem;">${escH(initTxt)}</div>` : ''}
          </div>
          <div>
            <div class="wx-modal-sec-t">TA 最爱对你发的话</div>
            <div class="wx-modal-pills">${otherPh}</div>
          </div>
          <div>
            <div class="wx-modal-sec-t">你最爱对 TA 说的话</div>
            <div class="wx-modal-pills">${selfPh}</div>
          </div>
        </div>`;
      dialog.showModal();
    };
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !this.isModalOpen() && this.tocOpen && this.setTOC) {
        this.setTOC(false);
      }
    });
    document.querySelectorAll('[data-friend-id]').forEach((el) => {
      const fid = el.dataset.friendId;
      if (profiles[fid]) {
        el.addEventListener('click', () => openModal(fid));
        el.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            openModal(fid);
          }
        });
      } else {
        el.style.cursor = 'default';
      }
    });
  }

  initSeasonControls() {
    const dataEl = document.getElementById('seasonData');
    const svg = document.getElementById('seasonSvg');
    const out = document.getElementById('seasonHoverInfo');
    const heading = document.getElementById('seasonHeading');
    const qWrap = document.getElementById('seasonQuarters');
    if (!dataEl || !svg) return;
    let d;
    try { d = JSON.parse(dataEl.textContent || '{}'); } catch (e) { return; }
    let unit = 'total'; // 'total' | 'avg'
    let dir = 'all';    // 'all' | 'self'

    const bindTips = () => {
      if (!out) return;
      svg.querySelectorAll('[data-season-tip]').forEach((el) => {
        el.addEventListener('mouseenter', () => { out.textContent = el.dataset.seasonTip; });
      });
    };

    const render = () => {
      const series = dir === 'self'
        ? (unit === 'avg' ? d.self_avgs : d.self_counts)
        : (unit === 'avg' ? d.all_avgs : d.all_counts);
      const totals = dir === 'self' ? d.self_counts : d.all_counts;
      const covered = d.covered_days || new Array(12).fill(30);
      const partials = new Set(d.partial_months || []);
      const maxV = Math.max(...series, 1);
      const totalY = totals.reduce((a, b) => a + b, 0) || 1;
      let peakIdx = 0;
      series.forEach((v, idx) => { if (v > series[peakIdx]) peakIdx = idx; });
      const peakM = peakIdx + 1;
      const unitLbl = unit === 'avg' ? '条/天' : '条';
      const dirLbl = dir === 'self' ? '我发出的' : '全部收发';

      const svgW = 880, svgH = 195, padL = 10, padR = 10, padT = 26, padB = 28;
      const plotW = svgW - padL - padR, plotH = svgH - padT - padB, baseY = padT + plotH;
      const step = plotW / 12, barW = step * 0.64;

      let grid = '';
      [0.33, 0.66, 1.0].forEach((f) => {
        const gy = (baseY - f * plotH).toFixed(1);
        grid += `<line x1="${padL}" y1="${gy}" x2="${svgW - padR}" y2="${gy}" stroke="var(--line)" stroke-dasharray="3 4"/>`;
      });

      const pts = [];
      let bars = '', labels = '', dots = '';
      series.forEach((val, idx) => {
        const m = idx + 1;
        const cx = padL + (idx + 0.5) * step;
        const bh = val > 0 ? Math.max((val / maxV) * plotH, 4) : 2;
        const by = baseY - bh;
        const isPeak = (idx === peakIdx);
        const isPartial = partials.has(m);
        const fill = isPeak ? 'url(#seasonBarPeak)' : 'url(#seasonBar)';
        const partNote = isPartial ? `（统计 ${covered[idx]} 天 · 进行中）` : '';
        const tip = unit === 'avg'
          ? `${m}月（${dirLbl}）：日均 ${val.toLocaleString()} 条 · 累计 ${(totals[idx] || 0).toLocaleString()} 条${partNote}`
          : `${m}月（${dirLbl}）：${val.toLocaleString()} 条（占 ${(val / totalY * 100).toFixed(1)}%）${partNote}`;
        bars += `<rect class="season-bar" x="${(cx - barW / 2).toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="5" fill="${fill}" style="--d:${(0.03 * idx).toFixed(2)}s" data-season-tip="${tip}"><title>${tip}</title></rect>`;
        pts.push([cx, by]);
        const lblFill = isPeak ? 'var(--coral)' : 'var(--ink-faint)';
        const lblWt = isPeak ? '800' : '500';
        labels += `<text x="${cx.toFixed(1)}" y="${(baseY + 20).toFixed(1)}" text-anchor="middle" fill="${lblFill}" font-size="12" font-weight="${lblWt}">${m}月${isPartial ? '*' : ''}</text>`;
        if (isPeak) {
          const valTxt = val >= 10000 ? `${(val / 1000).toFixed(1)}k` : `${val.toLocaleString()}${unit === 'avg' ? '/天' : ''}`;
          dots += `<circle class="peak-ring" cx="${cx.toFixed(1)}" cy="${by.toFixed(1)}" r="6"/><circle class="peak-dot" cx="${cx.toFixed(1)}" cy="${by.toFixed(1)}" r="5" data-season-tip="${tip}"/><text x="${cx.toFixed(1)}" y="${Math.max(by - 12, 14).toFixed(1)}" text-anchor="middle" fill="var(--berry)" font-size="12" font-weight="800">${valTxt}</text>`;
        } else {
          dots += `<circle cx="${cx.toFixed(1)}" cy="${by.toFixed(1)}" r="3.2" fill="var(--card)" stroke="var(--coral)" stroke-width="2" data-season-tip="${tip}"><title>${tip}</title></circle>`;
        }
      });

      let dLine = `M ${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
      for (let i = 0; i < pts.length - 1; i++) {
        const mx = ((pts[i][0] + pts[i + 1][0]) / 2).toFixed(1);
        dLine += ` C ${mx},${pts[i][1].toFixed(1)} ${mx},${pts[i + 1][1].toFixed(1)} ${pts[i + 1][0].toFixed(1)},${pts[i + 1][1].toFixed(1)}`;
      }
      const dArea = `${dLine} L ${pts[11][0].toFixed(1)},${baseY.toFixed(1)} L ${pts[0][0].toFixed(1)},${baseY.toFixed(1)} Z`;

      svg.innerHTML = `
        <defs>
          <linearGradient id="seasonAreaGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#07c160" stop-opacity="0.22"/><stop offset="100%" stop-color="#07c160" stop-opacity="0.0"/></linearGradient>
          <linearGradient id="seasonBar" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#95ec69" stop-opacity="0.65"/><stop offset="100%" stop-color="#07c160" stop-opacity="0.28"/></linearGradient>
          <linearGradient id="seasonBarPeak" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#07c160" stop-opacity="0.88"/><stop offset="100%" stop-color="#07c160" stop-opacity="0.42"/></linearGradient>
        </defs>
        ${grid}
        <line x1="${padL}" y1="${baseY}" x2="${svgW - padR}" y2="${baseY}" stroke="var(--line)" stroke-width="1.2"/>
        <path class="spline-area" d="${dArea}" fill="url(#seasonAreaGrad)"/>
        ${bars}
        <path class="spline-path" d="${dLine}"/>
        ${dots}
        ${labels}`;

      if (heading) {
        heading.textContent = unit === 'avg'
          ? `${peakM} 月日均最密（${series[peakIdx].toLocaleString()} ${unitLbl}）`
          : `${peakM} 月，是你这一年最热络的月份`;
      }
      if (out) {
        const starNote = partials.size ? ' · * 标注月份未满整月' : '';
        out.textContent = `峰值：${peakM}月 · ${series[peakIdx].toLocaleString()} ${unitLbl}${starNote}`;
      }
      if (qWrap) {
        const qSpecs = [
          ['春季 · 3–5月', [2, 3, 4]],
          ['夏季 · 6–8月', [5, 6, 7]],
          ['秋季 · 9–11月', [8, 9, 10]],
          ['冬季 · 12–2月', [11, 0, 1]],
        ];
        const qVals = qSpecs.map(([name, idxs]) => {
          const sum = idxs.reduce((a, i) => a + (totals[i] || 0), 0);
          const days = idxs.reduce((a, i) => a + (covered[i] || 0), 0) || 1;
          return { name, sum, val: unit === 'avg' ? Math.round(sum / days) : sum };
        });
        const bestVal = Math.max(...qVals.map(x => x.val));
        qWrap.innerHTML = qVals.map(q => `
          <div class="sq-card${q.val === bestVal ? ' best' : ''}">
            <span class="sq-name">${q.name}</span>
            <span class="sq-val">${q.val.toLocaleString()}${unit === 'avg' ? '<span style="font-size:.55em;font-weight:500;margin-left:2px;">/天</span>' : ''}</span>
            <span class="sq-pct">${unit === 'avg' ? `累计 ${q.sum.toLocaleString()} 条` : `占全年 ${(q.sum / totalY * 100).toFixed(1)}%`}</span>
          </div>`).join('');
      }
      bindTips();
    };

    document.querySelectorAll('[data-season-unit]').forEach((btn) => {
      btn.addEventListener('click', () => {
        unit = btn.dataset.seasonUnit;
        document.querySelectorAll('[data-season-unit]').forEach(b => b.classList.toggle('active', b === btn));
        render();
      });
    });
    document.querySelectorAll('[data-season-dir]').forEach((btn) => {
      btn.addEventListener('click', () => {
        dir = btn.dataset.seasonDir;
        document.querySelectorAll('[data-season-dir]').forEach(b => b.classList.toggle('active', b === btn));
        render();
      });
    });
    bindTips();
  }

  initWeeklyControls() {
    const dataEl = document.getElementById('weeklyData');
    const chartEl = document.getElementById('weeklyBarChart');
    const cardsEl = document.getElementById('weeklyCards');
    const heading = document.getElementById('weeklyHeading');
    const lead = document.getElementById('weeklyLead');
    if (!dataEl || !chartEl) return;
    let d;
    try { d = JSON.parse(dataEl.textContent || '{}'); } catch (e) { return; }
    const names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];

    const render = (mode) => {
      const wk = mode === 'self' ? d.self : d.all;
      if (!wk || !wk.counts) return;
      const counts = wk.counts;
      const avgs = wk.daily_avgs || counts;
      const peakIdx = wk.peak_idx || 0;
      const maxV = Math.max(...avgs, 1);
      chartEl.innerHTML = avgs.map((avgVal, i) => {
        const hPct = avgVal > 0 ? Math.max(Math.round(avgVal / maxV * 1000) / 10, 6) : 2;
        const isPeak = i === peakIdx;
        const isWeekend = i >= 5;
        const fillCls = isPeak ? ' peak' : (isWeekend ? ' wk-weekend' : '');
        const valTxt = avgVal >= 10000 ? `${(avgVal / 1000).toFixed(1)}k` : avgVal.toLocaleString();
        return `<div class="bar-col${isPeak ? ' is-peak' : ''}" title="${names[i]}：日均 ${avgVal.toLocaleString()} 条 · 累计 ${counts[i].toLocaleString()} 条">
          <div class="bar-val" style="opacity:1;transform:none;">${valTxt}</div>
          <div class="bar-fill${fillCls}" style="--h:${hPct}%;--d:${(0.05 * i).toFixed(2)}s;max-width:56px;"></div>
          <div class="bar-lbl">${names[i]}</div>
        </div>`;
      }).join('');
      if (heading) heading.textContent = `每到「${wk.peak_day}」，${mode === 'self' ? '你主动发得最密' : '你的微信最热闹'}`;
      if (lead) {
        const wd = wk.workday_daily_avg || 0, we = wk.weekend_daily_avg || 0;
        lead.textContent = wd > we * 1.1
          ? '工作日火力全开，周末偷偷把世界调成静音。'
          : (we > wd * 1.1 ? '工作日专心搬砖，周末才是你真正的社交主场。' : '无论工作日还是周末，你都保持着稳定的连接频率。');
      }
      if (cardsEl) {
        cardsEl.innerHTML = `
          <div class="wk-card"><div class="wk-k">一周最热闹</div><div class="wk-v green">${wk.peak_day} · 日均 ${wk.peak_daily_avg.toLocaleString()}</div><div class="wk-s">全年累计 ${wk.peak_count.toLocaleString()} 条</div></div>
          <div class="wk-card"><div class="wk-k">工作日 vs 周末日均</div><div class="wk-v">${wk.workday_daily_avg.toLocaleString()} <span style="font-size:.65em;color:var(--ink-faint);font-weight:500;">/</span> <span style="color:var(--tangerine)">${wk.weekend_daily_avg.toLocaleString()}</span></div><div class="wk-s">整体倾向：${wk.label}</div></div>
          <div class="wk-card"><div class="wk-k">一周最安静</div><div class="wk-v orange">${wk.quiet_day} · 日均 ${wk.quiet_daily_avg.toLocaleString()}</div><div class="wk-s">全年累计 ${(counts[avgs.indexOf(wk.quiet_daily_avg)] || 0).toLocaleString()} 条</div></div>`;
      }
    };

    document.querySelectorAll('[data-weekly-dir]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-weekly-dir]').forEach(b => b.classList.toggle('active', b === btn));
        render(btn.dataset.weeklyDir);
      });
    });
  }

  initClockControls() {
    const dataEl = document.getElementById('clockData');
    const svg = document.getElementById('clockSvg');
    const out = document.getElementById('clockHoverInfo');
    const kicker = document.getElementById('clockKicker');
    const heading = document.getElementById('clockHeading');
    const lead = document.getElementById('clockLead');
    if (!dataEl || !svg) return;
    let d;
    try { d = JSON.parse(dataEl.textContent || '{}'); } catch (e) { return; }

    const bindTips = () => {
      if (!out) return;
      svg.querySelectorAll('[data-clock-tip]').forEach((el) => {
        el.addEventListener('mouseenter', () => { out.textContent = el.dataset.clockTip; });
      });
    };

    const render = (mode) => {
      const hourly = mode === 'all' ? d.all_hourly : d.self_hourly;
      const peakH = mode === 'all' ? d.peak_all : d.peak_self;
      const chrono = mode === 'all' ? d.chrono_all : d.chrono_self;
      const dirLbl = mode === 'all' ? '全部消息' : '我发出的';
      const maxV = Math.max(...hourly, 1);
      const totalH = hourly.reduce((a, b) => a + b, 0) || 1;
      const svgW = 880, svgH = 195, padL = 10, padR = 10, padT = 26, padB = 28;
      const plotW = svgW - padL - padR, plotH = svgH - padT - padB, baseY = padT + plotH;
      const step = plotW / 24, barW = step * 0.68;

      let grid = '';
      [0.33, 0.66, 1.0].forEach((f) => {
        const gy = (baseY - f * plotH).toFixed(1);
        grid += `<line x1="${padL}" y1="${gy}" x2="${svgW - padR}" y2="${gy}" stroke="var(--line)" stroke-dasharray="3 4"/>`;
      });
      let rects = '', labels = '', peakMarker = '';
      hourly.forEach((val, h) => {
        const cx = padL + (h + 0.5) * step;
        const bh = val > 0 ? Math.max((val / maxV) * plotH, 3) : 2;
        const by = baseY - bh;
        const isPeak = h === peakH;
        const fill = isPeak ? '#07c160' : (h < 6 ? '#576b95' : (h < 12 ? '#fa9d3b' : (h < 18 ? '#7ae59a' : '#26b868')));
        const hh = String(h).padStart(2, '0');
        const tip = `${hh}:00–${hh}:59（${dirLbl}）· ${val.toLocaleString()} 条（占 ${(val / totalH * 100).toFixed(1)}%）`;
        rects += `<rect class="season-bar" x="${(cx - barW / 2).toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="4" fill="${fill}" style="--d:${(0.02 * h).toFixed(2)}s" data-clock-tip="${tip}"><title>${tip}</title></rect>`;
        if (isPeak) {
          const valTxt = val >= 10000 ? `${(val / 1000).toFixed(1)}k` : val.toLocaleString();
          peakMarker = `<text x="${cx.toFixed(1)}" y="${Math.max(by - 9, 14).toFixed(1)}" text-anchor="middle" fill="var(--coral)" font-size="12" font-weight="800">${valTxt}</text>`;
        }
        if ([0, 3, 6, 9, 12, 15, 18, 21, 23].includes(h)) {
          labels += `<text x="${cx.toFixed(1)}" y="${(baseY + 19).toFixed(1)}" text-anchor="middle" fill="${isPeak ? 'var(--coral)' : 'var(--ink-faint)'}" font-size="11" font-weight="${isPeak ? '800' : '500'}">${hh}:00</text>`;
        }
      });
      svg.innerHTML = `${grid}<line x1="${padL}" y1="${baseY}" x2="${svgW - padR}" y2="${baseY}" stroke="var(--line)" stroke-width="1.2"/>${rects}${peakMarker}${labels}`;
      const ph = String(peakH).padStart(2, '0');
      if (kicker) kicker.textContent = `24 小时生物钟 · ${chrono.badge || ''}`;
      if (heading) heading.textContent = `你是「${chrono.title || '全天候在线搭子'}」`;
      if (lead) lead.textContent = `${chrono.subtitle || ''}，最活跃的时刻在 ${ph}:00 前后。`;
      if (out) out.textContent = `峰值时段（${dirLbl}）：${ph}:00–${ph}:59 · ${(hourly[peakH] || 0).toLocaleString()} 条`;
      bindTips();
    };

    document.querySelectorAll('[data-clock-dir]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-clock-dir]').forEach(b => b.classList.toggle('active', b === btn));
        render(btn.dataset.clockDir);
      });
    });
    bindTips();
  }

  initTheme() {
    const btn = document.getElementById('themeToggle');
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (!btn || !meta) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const getStored = () => { try { return localStorage.getItem('wememo-color-scheme'); } catch (e) { return null; } };
    const isRenderedDark = () => {
      const s = getStored();
      return s ? s === 'dark' : mq.matches;
    };
    const syncBtn = () => { btn.textContent = isRenderedDark() ? '浅色' : '深色'; };
    syncBtn();
    mq.addEventListener('change', syncBtn);
    window.addEventListener('storage', (e) => {
      if (e.key === 'wememo-color-scheme') {
        meta.content = e.newValue || 'light dark';
        syncBtn();
      }
    });
    btn.addEventListener('click', () => {
      const target = isRenderedDark() ? 'light' : 'dark';
      const sys = mq.matches ? 'dark' : 'light';
      try {
        if (target === sys) localStorage.removeItem('wememo-color-scheme');
        else localStorage.setItem('wememo-color-scheme', target);
      } catch (e) {}
      meta.content = (target === sys) ? 'light dark' : target;
      syncBtn();
    });
  }

  initPosterExport() {
    const dataEl = document.getElementById('posterData');
    const btns = Array.from(document.querySelectorAll('[data-export-poster]'));
    const dialog = document.getElementById('posterModal');
    const previewImg = document.getElementById('posterPreviewImg');
    const urlInput = document.getElementById('posterQrUrl');
    const qrToggle = document.getElementById('posterQrEnable');
    const dlBtn = document.getElementById('posterDownloadBtn');
    if (!dataEl || !btns.length || !dialog) return;
    let p;
    try { p = JSON.parse(dataEl.textContent || '{}'); } catch (e) { return; }

    let ratioMode = 'xhs'; // 'xhs' (3:4 1080x1440) | 'moments' (9:16 1080x1920)
    let latestDataUrl = '';
    let cachedAvImg = undefined;

    // --- Pure Offline ISO/IEC 18004 QR Code Generator (Byte Mode, EC Level M, V1-V6) ---
    const makeQrMatrix = (text) => {
      const bytes = Array.from(new TextEncoder().encode(String(text || 'https://github.com/zlk1367702946/WeMemo')));
      // [version, size, totalDataCW, ecPerBlock, numBlocks, alignCoords]
      const VERSIONS = [
        [1, 21, 16, 10, 1, []],
        [2, 25, 28, 16, 1, [6, 18]],
        [3, 29, 44, 26, 1, [6, 22]],
        [4, 33, 64, 18, 2, [6, 26]],
        [5, 37, 86, 24, 2, [6, 30]],
        [6, 41, 108, 16, 4, [6, 34]],
      ];
      let spec = VERSIONS.find(v => bytes.length <= v[2] - 2);
      if (!spec) {
        spec = VERSIONS[VERSIONS.length - 1];
        bytes.length = spec[2] - 2;
      }
      const [, size, totalDataCW, ecLen, numBlocks, aligns] = spec;

      // GF(256) with primitive polynomial 0x11d
      const EXP = new Uint8Array(512), LOG = new Uint8Array(256);
      let x = 1;
      for (let i = 0; i < 255; i++) {
        EXP[i] = x; LOG[x] = i;
        x = (x << 1) ^ (x & 0x80 ? 0x11d : 0);
      }
      for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
      const gfMul = (a, b) => (a === 0 || b === 0) ? 0 : EXP[LOG[a] + LOG[b]];

      const rsGen = (deg) => {
        let g = [1];
        for (let i = 0; i < deg; i++) {
          const next = new Array(g.length + 1).fill(0);
          for (let j = 0; j < g.length; j++) {
            next[j] ^= g[j];
            next[j + 1] ^= gfMul(g[j], EXP[i]);
          }
          g = next;
        }
        return g;
      };
      const rsEncode = (data, deg) => {
        const gen = rsGen(deg);
        const res = new Array(deg).fill(0);
        for (const b of data) {
          const factor = b ^ res[0];
          res.shift();
          res.push(0);
          if (factor !== 0) {
            for (let j = 0; j < deg; j++) res[j] ^= gfMul(gen[j + 1], factor);
          }
        }
        return res;
      };

      // Build bit stream: Mode 0100 (byte) + 8-bit length + bytes + terminator + pad
      const bits = [];
      const pushBits = (val, len) => { for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1); };
      pushBits(0b0100, 4);
      pushBits(bytes.length, 8);
      for (const b of bytes) pushBits(b, 8);
      const maxBits = totalDataCW * 8;
      pushBits(0, Math.min(4, maxBits - bits.length));
      while (bits.length % 8 !== 0) bits.push(0);
      const dataCW = [];
      for (let i = 0; i < bits.length; i += 8) {
        let b = 0;
        for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
        dataCW.push(b);
      }
      const padBytes = [0xec, 0x11];
      let pi = 0;
      while (dataCW.length < totalDataCW) dataCW.push(padBytes[pi++ % 2]);

      // Split into blocks, compute RS ECC, interleave
      const blockSize = totalDataCW / numBlocks;
      const dBlocks = [], eBlocks = [];
      for (let b = 0; b < numBlocks; b++) {
        const blk = dataCW.slice(b * blockSize, (b + 1) * blockSize);
        dBlocks.push(blk);
        eBlocks.push(rsEncode(blk, ecLen));
      }
      const finalCW = [];
      for (let i = 0; i < blockSize; i++) for (let b = 0; b < numBlocks; b++) finalCW.push(dBlocks[b][i]);
      for (let i = 0; i < ecLen; i++) for (let b = 0; b < numBlocks; b++) finalCW.push(eBlocks[b][i]);

      // Place function patterns
      const mat = Array.from({ length: size }, () => new Int8Array(size));
      const func = Array.from({ length: size }, () => new Uint8Array(size));
      const setMod = (r, c, dark) => {
        if (r >= 0 && r < size && c >= 0 && c < size) {
          mat[r][c] = dark ? 1 : 0;
          func[r][c] = 1;
        }
      };
      const drawFinder = (r0, c0) => {
        for (let dr = -1; dr <= 7; dr++) {
          for (let dc = -1; dc <= 7; dc++) {
            const rr = r0 + dr, cc = c0 + dc;
            if (rr < 0 || rr >= size || cc < 0 || cc >= size) continue;
            const inOuter = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
            const dark = inOuter && (
              dr === 0 || dr === 6 || dc === 0 || dc === 6 ||
              (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)
            );
            setMod(rr, cc, dark);
          }
        }
      };
      drawFinder(0, 0);
      drawFinder(0, size - 7);
      drawFinder(size - 7, 0);

      for (let i = 8; i < size - 8; i++) {
        setMod(6, i, i % 2 === 0);
        setMod(i, 6, i % 2 === 0);
      }
      for (const r of aligns) {
        for (const c of aligns) {
          if (func[r][c]) continue;
          for (let dr = -2; dr <= 2; dr++) {
            for (let dc = -2; dc <= 2; dc++) {
              const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
              setMod(r + dr, c + dc, dark);
            }
          }
        }
      }
      // Reserve format info strips + dark module
      for (let i = 0; i <= 8; i++) {
        if (!func[8][i]) func[8][i] = 1;
        if (!func[i][8]) func[i][8] = 1;
      }
      for (let i = size - 8; i < size; i++) {
        if (!func[8][i]) func[8][i] = 1;
        if (!func[i][8]) func[i][8] = 1;
      }
      setMod(size - 8, 8, true);

      // Zig-zag data bits with Mask 0: (r + c) % 2 === 0
      const allBits = [];
      for (const cw of finalCW) for (let i = 7; i >= 0; i--) allBits.push((cw >> i) & 1);
      let bi = 0, up = true;
      for (let right = size - 1; right >= 1; right -= 2) {
        if (right === 6) right = 5;
        for (let step = 0; step < size; step++) {
          const r = up ? (size - 1 - step) : step;
          for (const c of [right, right - 1]) {
            if (!func[r][c]) {
              const bit = bi < allBits.length ? allBits[bi++] : 0;
              mat[r][c] = ((r + c) % 2 === 0) ? (bit ^ 1) : bit;
            }
          }
        }
        up = !up;
      }

      // Format info: EC Level M (00) + Mask 0 (000) -> 0x5412
      const fmt = 0x5412;
      for (let i = 0; i < 15; i++) {
        const bit = (fmt >> i) & 1;
        // Around top-left
        if (i < 6) mat[i][8] = bit;
        else if (i === 6) mat[7][8] = bit;
        else if (i === 7) mat[8][8] = bit;
        else if (i === 8) mat[8][7] = bit;
        else mat[8][14 - i] = bit;
        // Split bottom-left & top-right
        if (i < 8) mat[8][size - 1 - i] = bit;
        else mat[size - 15 + i][8] = bit;
      }
      return mat;
    };

    const drawQr = (ctx, text, x, y, boxSize) => {
      const mat = makeQrMatrix(text);
      const n = mat.length;
      const quiet = 3;
      const total = n + quiet * 2;
      const cell = boxSize / total;
      roundRect(ctx, x, y, boxSize, boxSize, 18);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      ctx.fillStyle = '#111111';
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          if (mat[r][c]) {
            ctx.fillRect(
              Math.floor(x + (c + quiet) * cell),
              Math.floor(y + (r + quiet) * cell),
              Math.ceil(cell),
              Math.ceil(cell)
            );
          }
        }
      }
    };

    const roundRect = (ctx, x, y, w, h, r) => {
      ctx.beginPath();
      ctx.moveTo(x + r, y);
      ctx.arcTo(x + w, y, x + w, y + h, r);
      ctx.arcTo(x + w, y + h, x, y + h, r);
      ctx.arcTo(x, y + h, x, y, r);
      ctx.arcTo(x, y, x + w, y, r);
      ctx.closePath();
    };

    const wrapLines = (ctx, text, maxW) => {
      const lines = [];
      let line = '';
      for (const ch of String(text || '')) {
        if (ctx.measureText(line + ch).width > maxW && line) {
          lines.push(line);
          line = ch;
        } else {
          line += ch;
        }
      }
      if (line) lines.push(line);
      return lines;
    };

    const getAvatarImg = () => new Promise((resolve) => {
      if (cachedAvImg !== undefined) { resolve(cachedAvImg); return; }
      const src = p.self_avatar;
      if (!src || !String(src).startsWith('data:image/')) { cachedAvImg = null; resolve(null); return; }
      const img = new Image();
      img.onload = () => { cachedAvImg = img; resolve(img); };
      img.onerror = () => { cachedAvImg = null; resolve(null); };
      img.src = src;
    });

    const renderPoster = async () => {
      const metaScheme = document.querySelector('meta[name="color-scheme"]')?.content || 'light dark';
      const dark = metaScheme === 'dark' || (metaScheme === 'light dark' && window.matchMedia('(prefers-color-scheme: dark)').matches);
      const C = dark ? {
        bg: '#111111', card: '#1f1f1f', sub: '#2a2a2a', line: 'rgba(255,255,255,0.10)',
        ink: 'rgba(255,255,255,0.92)', soft: 'rgba(255,255,255,0.58)', faint: 'rgba(255,255,255,0.36)',
        green: '#07c160', bubble: '#286e46', bubbleInk: 'rgba(255,255,255,0.95)', blue: '#7d90a9',
      } : {
        bg: '#ededed', card: '#ffffff', sub: '#f7f7f7', line: 'rgba(0,0,0,0.08)',
        ink: 'rgba(0,0,0,0.90)', soft: 'rgba(0,0,0,0.56)', faint: 'rgba(0,0,0,0.36)',
        green: '#07c160', bubble: '#95ec69', bubbleInk: '#111111', blue: '#576b95',
      };
      const FONT = '-apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif';
      const isXhs = (ratioMode === 'xhs');
      const W = 1080, H = isXhs ? 1440 : 1920;
      const canvas = document.createElement('canvas');
      canvas.width = W;
      canvas.height = H;
      const ctx = canvas.getContext('2d');

      ctx.fillStyle = C.bg;
      ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = C.green;
      ctx.fillRect(0, 0, W, 14);

      const padX = 64;
      const cardW = W - padX * 2;
      const showQr = qrToggle ? qrToggle.checked : true;
      const qrUrl = (urlInput && urlInput.value.trim()) || p.promo_url || 'https://github.com/zlk1367702946/WeMemo';

      // Top bar
      ctx.fillStyle = C.green;
      ctx.font = `700 30px ${FONT}`;
      ctx.fillText(`${p.year || '2026'} 微信年度聊天报告`, padX, 92);
      ctx.fillStyle = C.faint;
      ctx.font = `500 24px ${FONT}`;
      const rangeTxt = p.date_range || `${p.year || '2026'} 年度存档`;
      ctx.fillText(rangeTxt, W - padX - ctx.measureText(rangeTxt).width, 90);

      // Card 1: Persona Hero
      const c1Y = 124;
      const c1H = isXhs ? 470 : 530;
      roundRect(ctx, padX, c1Y, cardW, c1H, 30);
      ctx.fillStyle = C.card;
      ctx.fill();
      ctx.strokeStyle = C.line;
      ctx.lineWidth = 2;
      ctx.stroke();

      const avSize = isXhs ? 98 : 110;
      const avX = padX + 42, avY = c1Y + 38;
      const avImg = await getAvatarImg();
      ctx.save();
      roundRect(ctx, avX, avY, avSize, avSize, 18);
      ctx.clip();
      if (avImg) {
        ctx.drawImage(avImg, avX, avY, avSize, avSize);
      } else {
        ctx.fillStyle = '#dff5e7';
        ctx.fillRect(avX, avY, avSize, avSize);
        ctx.fillStyle = C.green;
        ctx.font = `800 44px ${FONT}`;
        ctx.textAlign = 'center';
        ctx.fillText('我', avX + avSize / 2, avY + avSize * 0.66);
        ctx.textAlign = 'left';
      }
      ctx.restore();

      const tx = avX + avSize + 28;
      roundRect(ctx, tx, avY + 2, 224, 38, 10);
      ctx.fillStyle = 'rgba(7,193,96,0.13)';
      ctx.fill();
      ctx.fillStyle = C.green;
      ctx.font = `700 21px ${FONT}`;
      ctx.fillText(`年度社交人设 · ${p.mbti || '----'}`, tx + 16, avY + 28);

      ctx.fillStyle = C.ink;
      ctx.font = `800 ${isXhs ? 48 : 54}px ${FONT}`;
      ctx.fillText(p.persona_title || '微信年度观察家', tx, avY + (isXhs ? 92 : 102));

      // Green WeChat bubble quote
      const bX = padX + 42, bY = avY + avSize + 30, bW = cardW - 84;
      ctx.font = `500 ${isXhs ? 27 : 30}px ${FONT}`;
      const qLines = wrapLines(ctx, p.persona_quote || '', bW - 56).slice(0, 3);
      const lh = isXhs ? 40 : 45;
      const bH = Math.max(isXhs ? 104 : 118, qLines.length * lh + 38);
      roundRect(ctx, bX, bY, bW, bH, 18);
      ctx.fillStyle = C.bubble;
      ctx.fill();
      ctx.fillStyle = C.bubbleInk;
      qLines.forEach((ln, idx) => ctx.fillText(ln, bX + 28, bY + 46 + idx * lh));

      // Stamps
      let sx = bX, sy = bY + bH + 28;
      ctx.font = `600 23px ${FONT}`;
      (p.stamps || []).slice(0, 5).forEach((st, idx) => {
        const txt = `#${st}`;
        const tw = ctx.measureText(txt).width + 34;
        if (sx + tw > padX + cardW - 36) { sx = bX; sy += 52; }
        roundRect(ctx, sx, sy, tw, 42, 10);
        ctx.fillStyle = idx % 2 === 0 ? 'rgba(7,193,96,0.11)' : 'rgba(87,107,149,0.12)';
        ctx.fill();
        ctx.fillStyle = idx % 2 === 0 ? C.green : C.blue;
        ctx.fillText(txt, sx + 17, sy + 28);
        sx += tw + 12;
      });

      // Card 2: 2x2 KPIs
      const c2Y = c1Y + c1H + 26;
      const gap = 20;
      const kw = (cardW - gap) / 2, kh = isXhs ? 186 : 210;
      const kpis = [
        { k: '年度收发对话', v: (p.total_messages || 0).toLocaleString(), u: '条', hi: true, sub: `亲手发出 ${(p.self_messages || 0).toLocaleString()} 条` },
        { k: '全年活跃天数', v: String(p.active_days || 0), u: '天', hi: false, sub: `最长连续在线 ${p.longest_streak || 0} 天` },
        { k: '今年新朋友', v: String(p.new_friends || 0), u: '位', hi: false, sub: `活跃聊天窗口 ${p.active_chats || 0} 个` },
        { k: '亲手打出的字数', v: p.chars_label || '0 字', u: '', hi: true, sub: p.books_label || '留下的每一句话' },
      ];
      kpis.forEach((item, i) => {
        const col = i % 2, row = Math.floor(i / 2);
        const x = padX + col * (kw + gap), y = c2Y + row * (kh + gap);
        roundRect(ctx, x, y, kw, kh, 24);
        ctx.fillStyle = C.card;
        ctx.fill();
        ctx.strokeStyle = C.line;
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = C.faint;
        ctx.font = `600 22px ${FONT}`;
        ctx.fillText(item.k, x + 32, y + 46);

        ctx.fillStyle = item.hi ? C.green : C.ink;
        ctx.font = `800 ${isXhs ? 50 : 56}px ${FONT}`;
        ctx.fillText(item.v, x + 32, y + (isXhs ? 114 : 126));
        if (item.u) {
          const vw = ctx.measureText(item.v).width;
          ctx.fillStyle = C.soft;
          ctx.font = `600 24px ${FONT}`;
          ctx.fillText(item.u, x + 40 + vw, y + (isXhs ? 110 : 122));
        }

        ctx.fillStyle = C.soft;
        ctx.font = `500 21px ${FONT}`;
        ctx.fillText(item.sub, x + 32, y + (isXhs ? 156 : 174));
      });

      let nextY = c2Y + kh * 2 + gap + 26;

      // On 9:16 Moments poster, also include Rhythm & Catchphrases card
      if (!isXhs) {
        const c3H = 390;
        roundRect(ctx, padX, nextY, cardW, c3H, 30);
        ctx.fillStyle = C.card;
        ctx.fill();
        ctx.strokeStyle = C.line;
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = C.faint;
        ctx.font = `700 23px ${FONT}`;
        ctx.fillText(`${p.year || '2026'} 个人表达速写`, padX + 40, nextY + 52);

        const facts = [
          ['生物钟类型', `${p.chronotype || '全天候在线搭子'} · 主动发声高峰 ${p.peak_hour || '10:00'}`],
          ['快乐指数', `全年发出 ${(p.haha_count || 0).toLocaleString()} 次「哈哈」 · 表情包 ${(p.emoji_count || 0).toLocaleString()} 个`],
          ['最常说的口头禅', (p.top_phrases || []).slice(0, 4).join('  /  ') || '暂无高频短句'],
        ];
        facts.forEach(([label, val], idx) => {
          const fy = nextY + 94 + idx * 92;
          roundRect(ctx, padX + 36, fy, cardW - 72, 76, 14);
          ctx.fillStyle = C.sub;
          ctx.fill();
          ctx.fillStyle = C.faint;
          ctx.font = `600 20px ${FONT}`;
          ctx.fillText(label, padX + 58, fy + 28);
          ctx.fillStyle = C.ink;
          ctx.font = `700 26px ${FONT}`;
          ctx.fillText(val, padX + 58, fy + 60);
        });
        nextY += c3H + 26;
      }

      // Bottom Promo QR Card (or compact footer if QR disabled)
      const qrBoxH = isXhs ? 250 : 260;
      const promoY = H - qrBoxH - 54;
      if (showQr) {
        roundRect(ctx, padX, promoY, cardW, qrBoxH, 28);
        ctx.fillStyle = C.card;
        ctx.fill();
        ctx.strokeStyle = C.line;
        ctx.lineWidth = 2;
        ctx.stroke();

        const qrSize = isXhs ? 186 : 196;
        const qrX = padX + cardW - qrSize - 32;
        const qrY = promoY + Math.round((qrBoxH - qrSize) / 2);
        drawQr(ctx, qrUrl, qrX, qrY, qrSize);

        const lx = padX + 42;
        roundRect(ctx, lx, promoY + 38, 176, 36, 9);
        ctx.fillStyle = 'rgba(7,193,96,0.13)';
        ctx.fill();
        ctx.fillStyle = C.green;
        ctx.font = `700 20px ${FONT}`;
        ctx.fillText('WeMemo · 微信年度报告', lx + 14, promoY + 63);

        ctx.fillStyle = C.ink;
        ctx.font = `800 34px ${FONT}`;
        ctx.fillText('扫码生成你的同款微信年报', lx, promoY + 124);

        ctx.fillStyle = C.soft;
        ctx.font = `500 23px ${FONT}`;
        ctx.fillText('开源免费 · 本地离线运行', lx, promoY + 168);

        const shortUrl = qrUrl.replace(/^https?:\\/\\//, '');
        ctx.fillStyle = C.blue;
        ctx.font = `600 21px ${FONT}`;
        ctx.fillText(shortUrl.length > 42 ? shortUrl.slice(0, 41) + '…' : shortUrl, lx, promoY + 210);
      } else {
        ctx.fillStyle = C.faint;
        ctx.font = `600 24px ${FONT}`;
        ctx.textAlign = 'center';
        ctx.fillText('WeMemo · 微信年度报告 · 本地离线生成', W / 2, H - 72);
        ctx.textAlign = 'left';
      }

      latestDataUrl = canvas.toDataURL('image/png');
      if (previewImg) previewImg.src = latestDataUrl;
    };

    const openPosterModal = () => {
      if (urlInput && !urlInput.value) urlInput.value = p.promo_url || 'https://github.com/zlk1367702946/WeMemo';
      dialog.showModal();
      renderPoster();
    };

    btns.forEach((btn) => btn.addEventListener('click', openPosterModal));

    document.querySelectorAll('[data-poster-ratio]').forEach((b) => {
      b.addEventListener('click', () => {
        ratioMode = b.dataset.posterRatio;
        document.querySelectorAll('[data-poster-ratio]').forEach(x => x.classList.toggle('active', x === b));
        renderPoster();
      });
    });
    if (qrToggle) qrToggle.addEventListener('change', () => {
      if (urlInput) urlInput.disabled = !qrToggle.checked;
      renderPoster();
    });
    if (urlInput) {
      let tmr = null;
      urlInput.addEventListener('input', () => {
        clearTimeout(tmr);
        tmr = setTimeout(renderPoster, 220);
      });
    }
    if (dlBtn) {
      dlBtn.addEventListener('click', async () => {
        if (!latestDataUrl) await renderPoster();
        const link = document.createElement('a');
        const tag = ratioMode === 'xhs' ? '小红书分享图' : '朋友圈长图';
        link.download = `我的${p.year || '2026'}微信年度报告_${tag}.png`;
        link.href = latestDataUrl;
        link.click();
        const orig = dlBtn.textContent;
        dlBtn.textContent = '已保存高清 PNG ✓';
        setTimeout(() => { dlBtn.textContent = orig; }, 2000);
      });
    }
  }

  initTilt() {
    if (this.reduceMotion) return;
    document.querySelectorAll('.persona-card').forEach((card) => {
      card.addEventListener('mousemove', (e) => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = `rotateY(${(x * 7).toFixed(2)}deg) rotateX(${(-y * 5).toFixed(2)}deg) translateY(-4px)`;
      });
      card.addEventListener('mouseleave', () => {
        card.style.transform = '';
      });
    });
  }

  initHeatmapTip() {
    const out = document.getElementById('hmHoverInfo');
    if (!out) return;
    let activeCell = null;
    document.querySelectorAll('.hm-cell[data-tip]').forEach((cell) => {
      cell.addEventListener('mouseenter', () => { out.textContent = cell.dataset.tip; });
      if (cell.classList.contains('hm-future')) return;
      cell.addEventListener('click', () => {
        if (activeCell && activeCell !== cell) activeCell.classList.remove('active');
        const isSame = activeCell === cell;
        cell.classList.toggle('active', !isSame);
        activeCell = isSame ? null : cell;
        out.textContent = activeCell ? activeCell.dataset.tip : '';
      });
    });
  }

  syncUI() {
    if (this.dots) this.dots.forEach((d, i) => d.classList.toggle('active', i === this.current));
    if (this.tocItems) this.tocItems.forEach((b) => b.classList.toggle('active', parseInt(b.dataset.tocIdx, 10) === this.current));
    if (this.counterEl) {
      const cur = String(this.current + 1).padStart(2, '0');
      const tot = String(this.slides.length).padStart(2, '0');
      this.counterEl.innerHTML = '<b>' + cur + '</b> / ' + tot;
    }
    if (this.progressBar) {
      const pct = this.slides.length > 1 ? (this.current / (this.slides.length - 1)) * 100 : 100;
      this.progressBar.style.width = pct + '%';
    }
    const hintBtn = document.getElementById('scrollHintBtn');
    if (hintBtn) hintBtn.classList.toggle('hidden', this.current >= this.slides.length - 1);
    try { sessionStorage.setItem('wememo_slide_idx', String(this.current)); } catch (e) {}
  }

  go(i, instant = false) {
    i = Math.max(0, Math.min(this.slides.length - 1, i));
    const prevIdx = this.current;
    this.current = i;
    if (this.deck) {
      if (instant || this.reduceMotion) {
        this.deck.style.transition = 'none';
        this.deck.style.transform = 'translate3d(0, -' + (i * 100) + '%, 0)';
        void this.deck.offsetHeight;
        this.deck.style.transition = '';
      } else {
        this.deck.style.transform = 'translate3d(0, -' + (i * 100) + '%, 0)';
      }
    }
    this.slides.forEach((s, idx) => {
      const isCur = idx === i;
      s.inert = !isCur;
      s.setAttribute('aria-hidden', isCur ? 'false' : 'true');
    });
    const targetSlide = this.slides[i];
    if (targetSlide) {
      targetSlide.classList.add('visible');
      const sc = targetSlide.querySelector('.slide-content');
      if (sc && sc.scrollTop > 0) sc.scrollTop = 0;
      this.countUp(targetSlide);
    }
    if (!instant && prevIdx !== i && this.slides[prevIdx]) {
      const oldSlide = this.slides[prevIdx];
      setTimeout(() => {
        if (this.slides[this.current] !== oldSlide) {
          oldSlide.classList.remove('visible');
        }
      }, 680);
    }
    this.syncUI();
  }

  keys() {
    document.addEventListener('keydown', (e) => {
      if (this.isModalOpen() || this.tocOpen) return;
      if (['ArrowDown', 'PageDown', ' '].includes(e.key)) {
        if (e.key === ' ' && document.activeElement && ['BUTTON', 'A'].includes(document.activeElement.tagName)) return;
        e.preventDefault();
        this.go(this.current + 1);
      }
      if (['ArrowUp', 'PageUp'].includes(e.key)) { e.preventDefault(); this.go(this.current - 1); }
      if (e.key === 'Home') { e.preventDefault(); this.go(0); }
      if (e.key === 'End') { e.preventDefault(); this.go(this.slides.length - 1); }
    });
  }

  wheel() {
    window.addEventListener('wheel', (e) => {
      if (this.isModalOpen() || this.tocOpen) return;
      if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      // Allow vertical scrolling inside a scrollable mobile slide before switching pages
      const curContent = this.slides[this.current] && this.slides[this.current].querySelector('.slide-content');
      if (curContent && curContent.scrollHeight > curContent.clientHeight + 4) {
        const atTop = curContent.scrollTop <= 2;
        const atBottom = curContent.scrollTop + curContent.clientHeight >= curContent.scrollHeight - 2;
        if ((e.deltaY > 0 && !atBottom) || (e.deltaY < 0 && !atTop)) return;
      }
      e.preventDefault();

      const absY = Math.abs(e.deltaY);
      const now = performance.now();
      clearTimeout(this.inertiaTimer);
      this.inertiaTimer = setTimeout(() => {
        this.inertiaBlocked = false;
        this.lastAbsDelta = 0;
      }, 160);

      if (absY < 10) return;

      const isNewImpulse = (now - this.lastStepAt > 450) && (absY > this.lastAbsDelta * 1.45 + 8);
      if (this.locked || (this.inertiaBlocked && !isNewImpulse)) {
        this.lastAbsDelta = absY;
        return;
      }

      this.locked = true;
      this.inertiaBlocked = true;
      this.lastAbsDelta = absY;
      this.lastStepAt = now;
      this.go(this.current + (e.deltaY > 0 ? 1 : -1));
      setTimeout(() => { this.locked = false; }, 600);
    }, { passive: false });
  }

  touch() {
    let y0 = null;
    let startAtTop = true;
    let startAtBottom = true;
    window.addEventListener('touchstart', (e) => {
      if (this.isModalOpen() || this.tocOpen) return;
      y0 = e.touches[0].clientY;
      const sc = this.slides[this.current] && this.slides[this.current].querySelector('.slide-content');
      if (sc && sc.scrollHeight > sc.clientHeight + 4) {
        startAtTop = sc.scrollTop <= 4;
        startAtBottom = sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 4;
      } else {
        startAtTop = true;
        startAtBottom = true;
      }
    }, { passive: true });
    window.addEventListener('touchend', (e) => {
      if (y0 === null || this.isModalOpen() || this.tocOpen) return;
      const dy = y0 - e.changedTouches[0].clientY;
      if (dy > 48 && startAtBottom) this.go(this.current + 1);
      else if (dy < -48 && startAtTop) this.go(this.current - 1);
      y0 = null;
    }, { passive: true });
  }
}

new SlideDeck();
"""


# ---------------------------------------------------------------------------
# 各屏 body：数据驱动
# ---------------------------------------------------------------------------
def _slide_cover(overview, annual=None):
    annual = annual or {}
    span = _num(overview.get("date_span_days", 0)) or 0
    total = overview.get("total_messages", 0) or 0
    year = annual.get("year") or "2026"
    active_days = annual.get("active_days")
    start_d = annual.get("start_date")
    end_d = annual.get("end_date")
    self_av = annual.get("self_avatar")
    av_self = _avatar_html(self_av, "我", "av-md")
    wx_icon_av = (
        '<span class="av av-md" style="background:#07c160;border:none;display:inline-grid;place-items:center;">'
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="#fff"><path d="M8.5 4C4.9 4 2 6.5 2 9.6c0 1.8 1 3.4 2.5 4.4l-.6 2.1 2.2-1.1c.8.2 1.6.3 2.4.3.3 0 .6 0 .9-.1-.2-.6-.3-1.2-.3-1.8 0-3 2.8-5.4 6.3-5.4.3 0 .6 0 .9.1C15.6 5.7 12.3 4 8.5 4zm7.4 5.2c-3 0-5.4 2-5.4 4.5s2.4 4.5 5.4 4.5c.7 0 1.3-.1 1.9-.3l1.8.9-.5-1.7c1.3-.8 2.2-2.1 2.2-3.4 0-2.5-2.4-4.5-5.4-4.5z"/></svg>'
        "</span>"
    )
    day_info = f"活跃 {active_days} 天" if active_days else f"历时 {span} 天"
    range_pill = (
        f"{start_d.replace('-', '.')} – {end_d.replace('-', '.')}"
        if start_d and end_d
        else f"{year} 年度聊天存档"
    )
    return f"""
<section class="slide" data-label="封面" data-chapter="年度回望">
  <div class="glow coral" style="width:46vw;height:46vw;top:-14vw;right:-10vw;"></div>
  <div class="glow sun" style="width:34vw;height:34vw;bottom:-12vw;left:-8vw;"></div>
  <div class="slide-content">
    <div class="cover-grid">
      <div class="cover-left">
        <div class="cover-top">
          <div class="kicker reveal" style="margin-bottom:.75rem;">{esc(year)} 微信年度报告 · {esc(day_info)}</div>
          <h1 class="cover-title reveal">我的 <span>{esc(year)}</span><br/>微信聊天报告</h1>
          <p class="cover-sub reveal">共记录 <b><span class="count" data-target="{esc(total)}">{esc(format(total, ","))}</span></b> 条对话，把这一年的关系、节奏与记忆重新整理给你。</p>
        </div>
        <div class="reveal"><button type="button" class="scroll-cue" style="margin-top:1.4rem;" data-go-next="1">开启年度回顾 ↓</button></div>
      </div>
      <div class="cover-chat-card reveal">
        <div class="cc-bar">
          <span>微信 · {esc(year)} 时光机</span>
          <span class="cc-dots">···</span>
        </div>
        <div class="cc-body">
          <div class="cc-time"><span class="wx-time-pill">{esc(range_pill)}</span></div>
          <div class="wx-msg-row">
            {wx_icon_av}
            <div class="wx-bubble other">这一年，你在微信里留下了 <b>{esc(format(total, ","))}</b> 条对话。准备好重温你的 {esc(year)} 了吗？</div>
          </div>
          <div class="wx-msg-row self">
            <div class="wx-bubble self">准备好了，展开看看！</div>
            {av_self}
          </div>
        </div>
        <div class="cc-input" aria-hidden="true">
          <span class="cc-input-dot"></span>
          <span class="cc-input-box"></span>
          <span class="cc-input-dot"></span>
        </div>
      </div>
    </div>
  </div>
</section>"""


def _slide_overview(overview, annual=None):
    annual = annual or {}
    total = _num(overview.get("total_messages", 0)) or 0
    chats = _num(overview.get("active_chat_count", 0)) or 0
    latency = overview.get("median_response_latency_minutes")
    active_days = annual.get("active_days") or overview.get("date_span_days") or 0
    daily_avg = round(total / active_days) if active_days else 0

    self_msgs = annual.get("self_messages") or 0
    self_pct = round(self_msgs / total * 100) if (self_msgs and total) else 0
    self_chars = annual.get("self_char_count") or 0
    books = annual.get("little_prince_books") or 0
    media = annual.get("media_counts") or {}
    haha = annual.get("haha_count") or 0

    aside_html = ""
    if self_chars > 0:
        char_str = f"{self_chars / 10000:.1f} 万字" if self_chars >= 10000 else f"{self_chars:,} 字"
        book_hint = f" · 约等于 {books} 本《小王子》" if books >= 0.3 else ""
        self_share_txt = f"你亲手发出 {self_msgs / 10000:.1f} 万条（占 {self_pct}%）" if self_msgs >= 10000 else (
            f"你亲手发出 {self_msgs:,} 条（占 {self_pct}%）" if self_msgs else ""
        )
        avg_line = (
            f'<span style="font-size:var(--small-size);color:var(--ink-soft);">'
            f'{esc(self_share_txt + " · ") if self_share_txt else ""}'
            f'日均约 <b><span class="count" data-target="{esc(daily_avg)}">0</span></b> 条</span>'
        ) if daily_avg else ""
        aside_html = (
            '<div class="ov-hero-aside">'
            f'<span class="ov-book-badge">亲手打出 <b>{esc(char_str)}</b>{esc(book_hint)}</span>'
            f"{avg_line}"
            "</div>"
        )

    eff_latency = latency if latency is not None else annual.get("median_reply_minutes")
    priv_cnt = _num(overview.get("total_private_contacts", 0)) or 0
    chat_note_html = f'<div class="ov-sub-note">含 {esc(priv_cnt)} 位私聊</div>' if priv_cnt else ""

    sub_cards = [
        f'<div class="ov-sub-card reveal"><div class="ov-sub-k">活跃会话</div>'
        f'<div class="ov-sub-v teal"><span class="roll-num" data-target="{esc(chats)}">{esc(format(chats, ","))}</span><span class="unit">个</span></div>'
        f"{chat_note_html}</div>"
    ]
    if eff_latency is not None:
        sub_cards.append(
            f'<div class="ov-sub-card reveal"><div class="ov-sub-k">中位回复时延</div>'
            f'<div class="ov-sub-v teal"><span class="roll-num" data-target="{esc(_num(eff_latency))}">{esc(_num(eff_latency))}</span><span class="unit">分钟</span></div>'
            f'<div class="ov-sub-note">私聊回复中位数</div></div>'
        )
    else:
        sub_cards.append(
            f'<div class="ov-sub-card reveal"><div class="ov-sub-k">活跃天数</div>'
            f'<div class="ov-sub-v teal"><span class="roll-num" data-target="{esc(active_days)}">{esc(format(active_days, ","))}</span><span class="unit">天</span></div></div>'
        )
    if annual:
        new_friends_cnt = _num(annual.get("new_friends_count", 0)) or 0
        nf_note = "今年新增验证" if annual.get("new_friends_method") == "verified" else "今年新聊私聊"
        sub_cards.append(
            f'<div class="ov-sub-card reveal"><div class="ov-sub-k">新朋友</div>'
            f'<div class="ov-sub-v green"><span class="roll-num" data-target="{esc(new_friends_cnt)}">{esc(format(new_friends_cnt, ","))}</span><span class="unit">位</span></div>'
            f'<div class="ov-sub-note">{esc(nf_note)}</div></div>'
        )
    else:
        business = _num(overview.get("business_contact_count", 0)) or 0
        sub_cards.append(
            f'<div class="ov-sub-card reveal"><div class="ov-sub-k">活跃私聊</div>'
            f'<div class="ov-sub-v"><span class="roll-num" data-target="{esc(business)}">{esc(format(business, ","))}</span><span class="unit">人</span></div></div>'
        )

    detail_pills = []
    if media.get("emoji"):
        detail_pills.append(f'<span class="media-pill">表情包 <b><span class="count" data-target="{esc(media["emoji"])}">0</span></b></span>')
    if media.get("image"):
        detail_pills.append(f'<span class="media-pill">图片 <b><span class="count" data-target="{esc(media["image"])}">0</span></b></span>')
    if media.get("voice"):
        detail_pills.append(f'<span class="media-pill">语音 <b><span class="count" data-target="{esc(media["voice"])}">0</span></b></span>')
    if haha > 0:
        detail_pills.append(f'<span class="media-pill">「哈哈」<b><span class="count" data-target="{esc(haha)}">0</span></b> 次</span>')
    lm = annual.get("longest_message")
    if lm and lm.get("chars", 0) >= 80:
        detail_pills.append(
            f'<span class="media-pill">最长一次写了 <b><span class="count" data-target="{esc(lm["chars"])}">0</span></b> 字给「{esc(lm["chat_name"])}」</span>'
        )
    detail_html = f'<div class="ov-detail-row reveal">{"".join(detail_pills)}</div>' if detail_pills else ""

    return f"""
<section class="slide" data-label="概览" data-chapter="年度回望">
  <div class="glow teal" style="width:40vw;height:40vw;top:30%;left:-14vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">年度全景</div>
    <h2 class="reveal">这一年，你的微信有多热闹</h2>
    <div class="ov-layout">
      <div class="ov-hero reveal">
        <div>
          <div class="ov-hero-num"><span class="roll-num" data-target="{esc(total)}">{esc(format(total, ","))}</span></div>
          <div class="ov-hero-cap">条年度收发消息</div>
        </div>
        {aside_html}
      </div>
      <div class="ov-sub-grid">
        {''.join(sub_cards)}
      </div>
      {detail_html}
    </div>
  </div>
</section>"""


def _slide_heatmap(annual):
    hm = annual.get("daily_heatmap") if annual else None
    if not hm or len(hm) < 14:
        return ""
    year_str = annual.get("year") or hm[0]["d"][:4]
    try:
        yr = int(year_str)
    except ValueError:
        yr = 2026
    start_bound = annual.get("start_date") or hm[0]["d"]
    end_bound = annual.get("end_date") or hm[-1]["d"]

    day_map = {item["d"]: item for item in hm}
    vals = sorted(item["c"] for item in hm if item["c"] > 0)
    if not vals:
        return ""
    q1 = vals[int(len(vals) * 0.25)]
    q2 = vals[int(len(vals) * 0.55)]
    q3 = vals[int(len(vals) * 0.85)]

    start_d = date(yr, 1, 1)
    end_d = date(yr, 12, 31)
    pad = start_d.weekday()
    cells = ['<div class="hm-cell" style="opacity:0;pointer-events:none"></div>'] * pad
    cur = start_d
    idx = 0
    while cur <= end_d:
        ds = cur.strftime("%Y-%m-%d")
        col_i = (pad + idx) // 7
        delay = f"{min(col_i * 0.015, 0.78):.3f}s"
        if ds < start_bound or ds > end_bound:
            tip = f"{ds} · 未覆盖日期"
            cells.append(f'<div class="hm-cell hm-future" style="--hd:{delay}" data-tip="{esc(tip)}" title="{esc(tip)}"></div>')
        else:
            info = day_map.get(ds)
            c = info["c"] if info else 0
            top_c = info.get("t", "") if info else ""
            if c <= 0:
                lvl = ""
            elif c <= q1:
                lvl = " l1"
            elif c <= q2:
                lvl = " l2"
            elif c <= q3:
                lvl = " l3"
            else:
                lvl = " l4"
            tip = f"{ds} · {c:,} 条消息" + (f" · 最常聊「{top_c}」" if top_c and c > 0 else "")
            cells.append(f'<div class="hm-cell{lvl}" style="--hd:{delay}" data-tip="{esc(tip)}" title="{esc(tip)}"></div>')
        cur += timedelta(days=1)
        idx += 1

    fests = annual.get("special_days") or []
    fest_cards = ""
    for f in fests[:4]:
        av = _avatar_html(f.get("avatar"), f.get("top_chat"), "av-sm")
        fest_cards += (
            '<div class="fest-card reveal">'
            f'<div class="fest-top"><span class="fest-tag">{esc(f["label"])}</span><span class="fest-cnt"><span class="count" data-target="{esc(f["count"])}">0</span> 条</span></div>'
            f'<div class="fest-who">{av}<span class="w">{esc(f["top_chat"])}</span></div>'
            "</div>"
        )
    fest_html = f'<div class="fest-row">{fest_cards}</div>' if fest_cards else ""
    active_days = annual.get("active_days", len(vals))
    return f"""
<section class="slide" data-label="足迹" data-chapter="时间里的我">
  <div class="glow coral" style="width:40vw;height:40vw;top:-12vw;right:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">{esc(year_str)} 年度日历织锦 · 活跃 <span class="count" data-target="{esc(active_days)}">0</span> 天</div>
    <h2 class="reveal">每一格颜色，都是一天的对话温度</h2>
    <div class="heatmap-card reveal">
      <div class="hm-scroll"><div class="hm-grid">{''.join(cells)}</div></div>
      <div class="hm-foot">
        <span id="hmHoverInfo"></span>
        <span class="hm-scale">未覆盖 <i class="uncov"></i> · 无 <i style="background:var(--hm-0)"></i><i style="background:var(--hm-1)"></i><i style="background:var(--hm-2)"></i><i style="background:var(--hm-3)"></i><i style="background:var(--hm-4)"></i> 多</span>
      </div>
    </div>
    {fest_html}
  </div>
</section>"""


def _slide_moments(annual):
    if not annual or not (annual.get("peak_day") or annual.get("first_message")):
        return ""
    year = annual.get("year", "今年")
    cards = []

    peak = annual.get("peak_day")
    if peak:
        top_chat = peak.get("top_chat")
        chat_sub = f"那天聊得最多的是「{top_chat}」，一定发生了什么特别的事" if top_chat else "全年消息爆发最高的一天"
        av = _avatar_html(peak.get("avatar"), top_chat, "av-md") if top_chat else ""
        cards.append(
            '<div class="moment-card reveal">'
            f'<div class="moment-head"><div><div class="m-tag">最热闹的一天</div>'
            f'<div class="m-val">{esc(peak["date"])} · <span class="hi"><span class="roll-num" data-target="{esc(peak["count"])}">{esc(format(peak["count"], ","))}</span></span> 条</div></div>{av}</div>'
            f'<div class="m-sub">{esc(chat_sub)}</div>'
            "</div>"
        )

    night = annual.get("latest_night")
    if night:
        av = _avatar_html(night.get("avatar"), night.get("chat_name"), "av-md")
        cards.append(
            '<div class="moment-card reveal">'
            f'<div class="moment-head"><div><div class="m-tag">最晚的深夜记录</div>'
            f'<div class="m-val">凌晨 <span class="hi">{esc(night["time"])}</span> 还没睡</div></div>{av}</div>'
            f'<div class="m-sub">{esc(night["date"])} 在「{esc(night["chat_name"])}」发出消息 · 全年 0–5 点共发了 <span class="count" data-target="{esc(night["late_night_self_count"])}">0</span> 条</div>'
            "</div>"
        )

    first = annual.get("first_message")
    if first:
        av = _avatar_html(first.get("avatar"), first.get("chat_name"), "av-md")
        cards.append(
            '<div class="moment-card reveal">'
            f'<div class="moment-head"><div><div class="m-tag">{esc(year)} 第一声问候</div>'
            f'<div class="m-val"><span class="hi">{esc(first["datetime"])}</span></div></div>{av}</div>'
            f'<div class="m-sub">出现在「{esc(first["chat_name"])}」，拉开了这一年的序幕</div>'
            "</div>"
        )

    streaks = annual.get("streaks") or {}
    if streaks.get("longest_streak_days"):
        gap_days = streaks.get("quietest_gap_days") or 0
        gap_sub = (
            f" · 最安静空窗期 {gap_days} 天（{streaks.get('gap_start')} ~ {streaks.get('gap_end')}）"
            if gap_days > 0 else " · 几乎每天都在保持连接"
        )
        cards.append(
            '<div class="moment-card reveal">'
            '<div class="m-tag">最长连续在线</div>'
            f'<div class="m-val">连续 <span class="hi"><span class="roll-num" data-target="{esc(streaks["longest_streak_days"])}">{esc(streaks["longest_streak_days"])}</span></span> 天</div>'
            f'<div class="m-sub">{esc(streaks.get("streak_start"))} 至 {esc(streaks.get("streak_end"))}{esc(gap_sub)}</div>'
            "</div>"
        )

    return f"""
<section class="slide" data-label="记忆" data-chapter="时间里的我">
  <div class="glow coral" style="width:40vw;height:40vw;top:-10vw;left:-10vw;"></div>
  <div class="glow sun" style="width:30vw;height:30vw;bottom:-10vw;right:-6vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">{esc(year)} 记忆坐标</div>
    <h2 class="reveal">那些藏在时间里的特别时刻</h2>
    <div class="moments-grid">
      {''.join(cards)}
    </div>
  </div>
</section>"""


def _slide_seasons(annual):
    monthly = annual.get("monthly_counts") if annual else None
    if not monthly or sum(monthly) == 0:
        return ""
    monthly_self = annual.get("monthly_self_counts") or monthly
    monthly_avgs = annual.get("monthly_daily_avgs") or monthly
    monthly_self_avgs = annual.get("monthly_self_daily_avgs") or monthly_self
    covered_days = annual.get("month_covered_days") or [30] * 12
    partial_months = set(annual.get("partial_months") or [])
    peak_m = annual.get("peak_month", 1)
    max_v = max(monthly) or 1
    total_y = sum(monthly) or 1

    svg_w, svg_h = 880.0, 195.0
    pad_l, pad_r, pad_t, pad_b = 10.0, 10.0, 26.0, 28.0
    plot_w = svg_w - pad_l - pad_r
    plot_h = svg_h - pad_t - pad_b
    base_y = pad_t + plot_h
    step = plot_w / 12.0
    bar_w = step * 0.64

    grid_lines = ""
    for frac in (0.33, 0.66, 1.0):
        gy = base_y - frac * plot_h
        grid_lines += f'<line x1="{pad_l:.1f}" y1="{gy:.1f}" x2="{svg_w - pad_r:.1f}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="3 4"/>'

    bar_rects = []
    pts = []
    labels = []
    dots = []
    for idx, val in enumerate(monthly):
        m = idx + 1
        cx = pad_l + (idx + 0.5) * step
        bh = max((val / max_v) * plot_h, 4.0) if val > 0 else 2.0
        by = base_y - bh
        is_peak = (m == peak_m)
        is_partial = (m in partial_months)
        fill = "url(#seasonBarPeak)" if is_peak else "url(#seasonBar)"
        delay = f"{0.045 * idx:.2f}s"
        part_note = f"（统计 {covered_days[idx]} 天 · 进行中）" if is_partial else ""
        tip = f"{m}月：{val:,} 条（占全年 {val / total_y * 100:.1f}%）{part_note}"
        bar_rects.append(
            f'<rect class="season-bar" x="{cx - bar_w / 2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="5" fill="{fill}" style="--d:{delay}" data-season-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>'
        )
        pts.append((cx, by))
        lbl_fill = "var(--coral)" if is_peak else "var(--ink-faint)"
        lbl_wt = "800" if is_peak else "500"
        m_lbl = f"{m}月*" if is_partial else f"{m}月"
        labels.append(
            f'<text x="{cx:.1f}" y="{base_y + 20:.1f}" text-anchor="middle" fill="{lbl_fill}" '
            f'font-size="12" font-weight="{lbl_wt}">{m_lbl}</text>'
        )
        if is_peak:
            val_txt = f"{val / 1000:.1f}k" if val >= 10000 else f"{val:,}"
            dots.append(
                f'<circle class="peak-ring" cx="{cx:.1f}" cy="{by:.1f}" r="6"/>'
                f'<circle class="peak-dot" cx="{cx:.1f}" cy="{by:.1f}" r="5" data-season-tip="{esc(tip)}"/>'
                f'<text x="{cx:.1f}" y="{max(by - 12, 14):.1f}" text-anchor="middle" fill="var(--berry)" '
                f'font-size="12" font-weight="800">{esc(val_txt)}</text>'
            )
        else:
            dots.append(
                f'<circle cx="{cx:.1f}" cy="{by:.1f}" r="3.2" fill="var(--card)" stroke="var(--coral)" '
                f'stroke-width="2" data-season-tip="{esc(tip)}"><title>{esc(tip)}</title></circle>'
            )

    d_line = f"M {pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        mid_x = (x0 + x1) / 2.0
        d_line += f" C {mid_x:.1f},{y0:.1f} {mid_x:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    d_area = f"{d_line} L {pts[-1][0]:.1f},{base_y:.1f} L {pts[0][0]:.1f},{base_y:.1f} Z"

    q_data = [
        ("春季 · 3–5月", monthly[2] + monthly[3] + monthly[4]),
        ("夏季 · 6–8月", monthly[5] + monthly[6] + monthly[7]),
        ("秋季 · 9–11月", monthly[8] + monthly[9] + monthly[10]),
        ("冬季 · 12–2月", monthly[11] + monthly[0] + monthly[1]),
    ]
    best_q = max(q_data, key=lambda item: item[1])[0]
    q_cards = ""
    for qn, qv in q_data:
        cls = " best" if qn == best_q else ""
        q_cards += (
            f'<div class="sq-card{cls}">'
            f'<span class="sq-name">{esc(qn)}</span>'
            f'<span class="sq-val"><span class="roll-num" data-target="{esc(qv)}">{esc(format(qv, ","))}</span></span>'
            f'<span class="sq-pct">占全年 {qv / total_y * 100:.1f}%</span>'
            "</div>"
        )

    star_note = " · * 标注月份未满整月" if partial_months else ""
    peak_tip = f"峰值：{peak_m}月 · {monthly[peak_m - 1]:,} 条{star_note}"
    season_payload = json.dumps({
        "all_counts": monthly,
        "self_counts": monthly_self,
        "all_avgs": monthly_avgs,
        "self_avgs": monthly_self_avgs,
        "covered_days": covered_days,
        "partial_months": sorted(partial_months),
    }, ensure_ascii=False).replace("</", "<\\/")

    return f"""
<section class="slide" data-label="四季" data-chapter="时间里的我">
  <div class="glow sun" style="width:42vw;height:42vw;top:-14vw;right:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">四季轨迹 · 12 个月活跃曲线</div>
    <div class="slide-head-row reveal">
      <h2 id="seasonHeading">{esc(peak_m)} 月，是你这一年最热络的月份</h2>
      <div class="seg-group">
        <div class="seg-bar" role="group" aria-label="口径切换">
          <button type="button" class="seg-btn active" data-season-unit="total">总量</button>
          <button type="button" class="seg-btn" data-season-unit="avg">日均</button>
        </div>
        <div class="seg-bar" role="group" aria-label="方向切换">
          <button type="button" class="seg-btn active" data-season-dir="all">全部</button>
          <button type="button" class="seg-btn" data-season-dir="self">我发出的</button>
        </div>
      </div>
    </div>
    <div class="chart-wrap reveal" style="margin-top:.3rem;">
      <div class="season-svg-box">
        <svg class="season-svg" id="seasonSvg" viewBox="0 0 {int(svg_w)} {int(svg_h)}" preserveAspectRatio="xMidYMid meet">
          <defs>
            <linearGradient id="seasonAreaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#07c160" stop-opacity="0.22"/>
              <stop offset="100%" stop-color="#07c160" stop-opacity="0.0"/>
            </linearGradient>
            <linearGradient id="seasonBar" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#95ec69" stop-opacity="0.65"/>
              <stop offset="100%" stop-color="#07c160" stop-opacity="0.28"/>
            </linearGradient>
            <linearGradient id="seasonBarPeak" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#07c160" stop-opacity="0.88"/>
              <stop offset="100%" stop-color="#07c160" stop-opacity="0.42"/>
            </linearGradient>
          </defs>
          {grid_lines}
          <line x1="{pad_l:.1f}" y1="{base_y:.1f}" x2="{svg_w - pad_r:.1f}" y2="{base_y:.1f}" stroke="var(--line)" stroke-width="1.2"/>
          <path class="spline-area" d="{d_area}" fill="url(#seasonAreaGrad)"/>
          {''.join(bar_rects)}
          <path class="spline-path" d="{d_line}"/>
          {''.join(dots)}
          {''.join(labels)}
        </svg>
      </div>
      <div class="chart-legend" style="justify-content:space-between;margin-top:.4rem;">
        <span id="seasonHoverInfo">{esc(peak_tip)}</span>
        <span>节奏倾向：<b>{esc(annual.get("weekend_vs_weekday", ""))}</b></span>
      </div>
    </div>
    <div class="season-quarters reveal" id="seasonQuarters">{q_cards}</div>
    <script type="application/json" id="seasonData">{season_payload}</script>
  </div>
</section>"""


def _slide_weekly(annual):
    wk = (annual or {}).get("weekly")
    if not wk or not wk.get("counts") or sum(wk["counts"]) == 0:
        return ""
    wk_self = (annual or {}).get("weekly_self") or wk
    names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    counts = wk["counts"]
    avgs = wk.get("daily_avgs") or counts
    peak_idx = wk.get("peak_idx", 0)
    max_v = max(avgs) or 1

    bars = []
    for i, avg_val in enumerate(avgs):
        h_pct = max(round(avg_val / max_v * 100, 1), 6.0) if avg_val > 0 else 2.0
        is_peak = (i == peak_idx)
        is_weekend = (i >= 5)
        fill_cls = " peak" if is_peak else (" wk-weekend" if is_weekend else "")
        col_cls = " is-peak" if is_peak else ""
        delay = f"{0.07 * i:.2f}s"
        val_txt = f"{avg_val / 1000:.1f}k" if avg_val >= 10000 else f"{avg_val:,}"
        bars.append(
            f'<div class="bar-col{col_cls}" title="{names[i]}：日均 {avg_val:,} 条 · 累计 {counts[i]:,} 条">'
            f'<div class="bar-val" style="opacity:1;transform:none;">{esc(val_txt)}</div>'
            f'<div class="bar-fill{fill_cls}" style="--h:{h_pct}%;--d:{delay};max-width:56px;"></div>'
            f'<div class="bar-lbl">{names[i]}</div>'
            "</div>"
        )

    wd_avg = wk.get("workday_daily_avg", 0) or 0
    we_avg = wk.get("weekend_daily_avg", 0) or 0
    if wd_avg > we_avg * 1.1:
        wk_sub = "工作日火力全开，周末偷偷把世界调成静音。"
    elif we_avg > wd_avg * 1.1:
        wk_sub = "工作日专心搬砖，周末才是你真正的社交主场。"
    else:
        wk_sub = "无论工作日还是周末，你都保持着稳定的连接频率。"

    weekly_payload = json.dumps({"all": wk, "self": wk_self}, ensure_ascii=False).replace("</", "<\\/")

    return f"""
<section class="slide" data-label="每周" data-chapter="时间里的我">
  <div class="glow coral" style="width:40vw;height:40vw;top:-12vw;left:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">每周节奏 · 周一到周日（日均）</div>
    <div class="slide-head-row reveal">
      <h2 id="weeklyHeading">每到「{esc(wk.get("peak_day", "周五"))}」，你的微信最热闹</h2>
      <div class="seg-bar" role="group" aria-label="方向切换">
        <button type="button" class="seg-btn active" data-weekly-dir="all">全部</button>
        <button type="button" class="seg-btn" data-weekly-dir="self">我发出的</button>
      </div>
    </div>
    <p class="lead reveal" id="weeklyLead" style="margin-bottom:.35rem;">{esc(wk_sub)}</p>
    <div class="chart-wrap reveal" style="margin-top:.35rem;">
      <div class="bar-chart" id="weeklyBarChart" style="height:clamp(130px,26vh,205px);">
        {''.join(bars)}
      </div>
      <div class="chart-legend">
        <span><i class="legend-dot" style="background:#07c160"></i>工作日（周一至周五）</span>
        <span><i class="legend-dot" style="background:#fa9d3b"></i>周末（周六、周日）</span>
      </div>
    </div>
    <div class="weekly-cards reveal" id="weeklyCards">
      <div class="wk-card">
        <div class="wk-k">一周最热闹</div>
        <div class="wk-v green">{esc(wk.get("peak_day", ""))} · 日均 <span class="roll-num" data-target="{esc(wk.get("peak_daily_avg", 0))}">{esc(format(wk.get("peak_daily_avg", 0), ","))}</span></div>
        <div class="wk-s">全年累计 <span class="count" data-target="{esc(wk.get("peak_count", 0))}">0</span> 条</div>
      </div>
      <div class="wk-card">
        <div class="wk-k">工作日 vs 周末日均</div>
        <div class="wk-v"><span class="roll-num" data-target="{esc(wk.get("workday_daily_avg", 0))}">{esc(format(wk.get("workday_daily_avg", 0), ","))}</span> <span style="font-size:.65em;color:var(--ink-faint);font-weight:500;">/</span> <span style="color:var(--tangerine)"><span class="roll-num" data-target="{esc(wk.get("weekend_daily_avg", 0))}">{esc(format(wk.get("weekend_daily_avg", 0), ","))}</span></span></div>
        <div class="wk-s">整体倾向：{esc(wk.get("label", ""))}</div>
      </div>
      <div class="wk-card">
        <div class="wk-k">一周最安静</div>
        <div class="wk-v orange">{esc(wk.get("quiet_day", ""))} · 日均 <span class="roll-num" data-target="{esc(wk.get("quiet_daily_avg", 0))}">{esc(format(wk.get("quiet_daily_avg", 0), ","))}</span></div>
        <div class="wk-s">全年累计 <span class="count" data-target="{esc(counts[min(range(7), key=lambda i: avgs[i])])}">0</span> 条</div>
      </div>
    </div>
    <script type="application/json" id="weeklyData">{weekly_payload}</script>
  </div>
</section>"""


def _slide_clock(annual):
    hourly_all = annual.get("hourly_counts") if annual else None
    if not hourly_all or sum(hourly_all) == 0:
        return ""
    hourly_self = annual.get("hourly_self_counts") or hourly_all
    use_self = sum(hourly_self) > 0
    hourly = hourly_self if use_self else hourly_all
    peak_h = annual.get("peak_hour", 0)
    peak_h_all = annual.get("peak_hour_all", peak_h)
    chrono = annual.get("chronotype") or {}
    chrono_all = annual.get("chronotype_all") or chrono
    max_v = max(hourly) or 1
    total_h = sum(hourly) or 1

    svg_w, svg_h = 880.0, 195.0
    pad_l, pad_r, pad_t, pad_b = 10.0, 10.0, 26.0, 28.0
    plot_w = svg_w - pad_l - pad_r
    plot_h = svg_h - pad_t - pad_b
    base_y = pad_t + plot_h
    step = plot_w / 24.0
    bar_w = step * 0.68

    grid = ""
    for frac in (0.33, 0.66, 1.0):
        gy = base_y - frac * plot_h
        grid += f'<line x1="{pad_l:.1f}" y1="{gy:.1f}" x2="{svg_w - pad_r:.1f}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="3 4"/>'

    rects = []
    labels = []
    peak_marker = ""
    dir_lbl = "我发出的" if use_self else "全部消息"
    for h, val in enumerate(hourly):
        cx = pad_l + (h + 0.5) * step
        bh = max((val / max_v) * plot_h, 3.0) if val > 0 else 2.0
        by = base_y - bh
        is_peak = (h == peak_h)
        if is_peak:
            fill = "#07c160"
        elif 0 <= h < 6:
            fill = "#576b95"
        elif 6 <= h < 12:
            fill = "#fa9d3b"
        elif 12 <= h < 18:
            fill = "#7ae59a"
        else:
            fill = "#26b868"
        delay = f"{0.025 * h:.2f}s"
        tip = f"{h:02d}:00–{h:02d}:59（{dir_lbl}）· {val:,} 条（占 {val / total_h * 100:.1f}%）"
        rects.append(
            f'<rect class="season-bar" x="{cx - bar_w / 2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="4" fill="{fill}" style="--d:{delay}" data-clock-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>'
        )
        if is_peak:
            val_txt = f"{val / 1000:.1f}k" if val >= 10000 else f"{val:,}"
            peak_marker = (
                f'<text x="{cx:.1f}" y="{max(by - 9, 14):.1f}" text-anchor="middle" fill="var(--coral)" '
                f'font-size="12" font-weight="800">{esc(val_txt)}</text>'
            )
        if h in (0, 3, 6, 9, 12, 15, 18, 21, 23):
            lbl_fill = "var(--coral)" if is_peak else "var(--ink-faint)"
            labels.append(
                f'<text x="{cx:.1f}" y="{base_y + 19:.1f}" text-anchor="middle" fill="{lbl_fill}" '
                f'font-size="11" font-weight="{"800" if is_peak else "500"}">{h:02d}:00</text>'
            )

    peak_tip = f"峰值时段（{dir_lbl}）：{peak_h:02d}:00–{peak_h:02d}:59 · {hourly[peak_h]:,} 条"
    clock_payload = json.dumps({
        "self_hourly": hourly_self,
        "all_hourly": hourly_all,
        "peak_self": peak_h,
        "peak_all": peak_h_all,
        "chrono_self": chrono,
        "chrono_all": chrono_all,
    }, ensure_ascii=False).replace("</", "<\\/")

    return f"""
<section class="slide" data-label="昼夜" data-chapter="时间里的我">
  <div class="glow teal" style="width:42vw;height:42vw;bottom:-14vw;left:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal" id="clockKicker">24 小时生物钟 · {esc(chrono.get("badge", ""))}</div>
    <div class="slide-head-row reveal">
      <h2 id="clockHeading">你是「{esc(chrono.get("title", "全天候在线搭子"))}」</h2>
      <div class="seg-bar" role="group" aria-label="方向切换">
        <button type="button" class="seg-btn active" data-clock-dir="self">我发出的</button>
        <button type="button" class="seg-btn" data-clock-dir="all">全部</button>
      </div>
    </div>
    <p class="lead reveal" id="clockLead">{esc(chrono.get("subtitle", ""))}，最活跃的时刻在 {esc(f"{peak_h:02d}:00")} 前后。</p>
    <div class="chart-wrap reveal" style="margin-top:.7rem;">
      <svg class="season-svg" id="clockSvg" style="height:clamp(165px,31vh,240px);" viewBox="0 0 {int(svg_w)} {int(svg_h)}" preserveAspectRatio="xMidYMid meet">
        {grid}
        <line x1="{pad_l:.1f}" y1="{base_y:.1f}" x2="{svg_w - pad_r:.1f}" y2="{base_y:.1f}" stroke="var(--line)" stroke-width="1.2"/>
        {''.join(rects)}
        {peak_marker}
        {''.join(labels)}
      </svg>
      <div class="chart-legend" style="justify-content:space-between;">
        <span id="clockHoverInfo">{esc(peak_tip)}</span>
        <span style="display:inline-flex;flex-wrap:wrap;gap:.85rem;">
          <span><i class="legend-dot" style="background:#576b95"></i>凌晨</span>
          <span><i class="legend-dot" style="background:#fa9d3b"></i>上午</span>
          <span><i class="legend-dot" style="background:#7ae59a"></i>午后</span>
          <span><i class="legend-dot" style="background:#07c160"></i>晚间</span>
        </span>
      </div>
    </div>
    <script type="application/json" id="clockData">{clock_payload}</script>
  </div>
</section>"""


def _slide_friends(annual):
    if not annual or not annual.get("top_friend"):
        return ""
    tf = annual["top_friend"]
    profiles = annual.get("friend_profiles") or {}
    me_pct = round(tf["self_count"] / tf["total"] * 100, 1) if tf["total"] else 50.0
    ta_pct = round(100.0 - me_pct, 1)
    tf_av = _avatar_html(tf.get("avatar"), tf["name"], "av-hero")
    streak_txt = f" · 最长连续 {tf['longest_streak']} 天" if tf.get("longest_streak", 0) >= 3 else ""

    awards = []
    # Add distinct multi-dimensional awards without redundant duplication of top_friend when another friend qualifies
    md = annual.get("most_days_friend")
    if md and md.get("id") != tf.get("id"):
        awards.append(
            f'<div class="award-card reveal"{_friend_trigger_attrs(md.get("id"), profiles)}>'
            f'<div class="award-left">{_avatar_html(md.get("avatar"), md["name"], "av-md")}'
            f'<div><div class="a-role">陪伴天数最多</div><div class="a-name">{esc(md["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(md["days"])}">0</span> 天<small>全年共同在线</small></div>'
            "</div>"
        )
    ls = annual.get("longest_streak_friend")
    if ls and ls.get("id") != tf.get("id") and (not md or ls.get("id") != md.get("id")):
        awards.append(
            f'<div class="award-card reveal"{_friend_trigger_attrs(ls.get("id"), profiles)}>'
            f'<div class="award-left">{_avatar_html(ls.get("avatar"), ls["name"], "av-md")}'
            f'<div><div class="a-role">最长连续互动</div><div class="a-name">{esc(ls["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(ls["streak_days"])}">0</span> 天<small>连续不断联</small></div>'
            "</div>"
        )
    nc = annual.get("night_companion")
    if nc:
        awards.append(
            f'<div class="award-card reveal"{_friend_trigger_attrs(nc.get("id"), profiles)}>'
            f'<div class="award-left">{_avatar_html(nc.get("avatar"), nc["name"], "av-md")}'
            f'<div><div class="a-role">深夜陪聊官 · 0–5点</div><div class="a-name">{esc(nc["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(nc["night_count"])}">0</span><small>条深夜消息</small></div>'
            "</div>"
        )
    fr = annual.get("fastest_reply_friend")
    if fr:
        awards.append(
            f'<div class="award-card reveal"{_friend_trigger_attrs(fr.get("id"), profiles)}>'
            f'<div class="award-left">{_avatar_html(fr.get("avatar"), fr["name"], "av-md")}'
            f'<div><div class="a-role">秒回默契王</div><div class="a-name">{esc(fr["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(fr["median_minutes"])}">0</span> min<small>中位回复间隔</small></div>'
            "</div>"
        )
    mi = annual.get("most_initiated_friend")
    if mi:
        awards.append(
            f'<div class="award-card reveal"{_friend_trigger_attrs(mi.get("id"), profiles)}>'
            f'<div class="award-left">{_avatar_html(mi.get("avatar"), mi["name"], "av-md")}'
            f'<div><div class="a-role">你最常主动找的人</div><div class="a-name">{esc(mi["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(mi["count"])}">0</span> 次<small>主动开启话题</small></div>'
            "</div>"
        )
    tg = annual.get("top_group")
    if tg and len(awards) < 4:
        awards.append(
            '<div class="award-card reveal">'
            f'<div class="award-left">{_avatar_html(tg.get("avatar"), tg["name"], "av-md")}'
            f'<div><div class="a-role">年度最热闹聚集地</div><div class="a-name">{esc(tg["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(tg["count"])}">0</span><small>条群聊消息</small></div>'
            "</div>"
        )

    return f"""
<section class="slide" data-label="挚友" data-chapter="我的朋友圈">
  <div class="glow berry" style="width:40vw;height:40vw;top:-12vw;right:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">年度人物志</div>
    <h2 class="reveal">这一年，和你互动最多的人</h2>
    <div class="friends-layout">
      <div class="hero-friend reveal"{_friend_trigger_attrs(tf.get("id"), profiles)}>
        <div style="display:flex;align-items:center;gap:1rem;">
          {tf_av}
          <div>
            <div class="m-tag" style="color:var(--coral);font-weight:700;letter-spacing:.14em;">年度互动最多</div>
            <div class="hf-name">{esc(tf["name"])}</div>
          </div>
        </div>
        <div>
          <div class="hf-num"><span class="roll-num" data-target="{esc(tf["total"])}">{esc(format(tf["total"], ","))}</span><span style="font-size:.32em;color:var(--ink-soft);margin-left:.25em;">条私聊互动</span></div>
          <div class="m-sub" style="margin-top:.35rem;">占全部私聊 <b><span class="count" data-target="{esc(tf["share_pct"])}">0</span>%</b> · 一起聊了 <b><span class="count" data-target="{esc(tf["days"])}">0</span></b> 天{esc(streak_txt)} · 常在 <b>{esc(tf["peak_hour"])}</b> 出现</div>
        </div>
        <div>
          <div class="ratio-bar">
            <div class="me" style="--w:{me_pct}%"></div>
            <div class="ta" style="--w:{ta_pct}%"></div>
          </div>
          <div class="ratio-meta">
            <span>我发了 {esc(format(tf['self_count'], ","))} ({me_pct}%)</span>
            <span>TA发了 {esc(format(tf['other_count'], ","))} ({ta_pct}%)</span>
          </div>
        </div>
      </div>
      <div class="award-list">
        {''.join(awards[:4])}
      </div>
    </div>
  </div>
</section>"""


def _slide_interactions(annual):
    inter = annual.get("interactions") if annual else None
    if not inter:
        return ""
    profiles = annual.get("friend_profiles") or {}
    total_signals = (
        (inter.get("revoke_total") or 0)
        + (inter.get("quote_total") or 0)
        + (inter.get("voip_total") or 0)
        + (inter.get("transfer_count") or 0)
        + (inter.get("redpacket_count") or 0)
        + (inter.get("channels_count") or 0)
        + (inter.get("miniprogram_count") or 0)
    )
    if total_signals == 0:
        return ""

    share_sum = (inter.get("channels_count") or 0) + (inter.get("miniprogram_count") or 0)
    other_sum = (inter.get("link_count") or 0) + (inter.get("file_count") or 0) + (inter.get("location_count") or 0)
    money_sum = (inter.get("transfer_count") or 0) + (inter.get("redpacket_count") or 0)

    voice_svg = '<svg viewBox="0 0 18 18" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 9a.5.5 0 1 1-1 0 .5.5 0 0 1 1 0z" fill="currentColor"/><path d="M8 6.5a3.5 3.5 0 0 1 0 5"/><path d="M11 4.2a6.8 6.8 0 0 1 0 9.6"/></svg>'
    rp_svg = '<svg viewBox="0 0 16 16" width="12" height="12" fill="currentColor"><rect x="2.5" y="1.5" width="11" height="13" rx="2" opacity=".9"/><path d="M2.5 5.5c3 1.8 8 1.8 11 0" fill="none" stroke="#fff" stroke-width="1.2"/><circle cx="8" cy="6.8" r="1.3" fill="#ffc300"/></svg>'
    quote_svg = '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M6 5H3.5A1.5 1.5 0 0 0 2 6.5v3A1.5 1.5 0 0 0 3.5 11H5l1.5 1.5V11h.5"/><path d="M9.5 3.5h3A1.5 1.5 0 0 1 14 5v4a1.5 1.5 0 0 1-1.5 1.5H11L9.5 12v-1.5H9"/></svg>'
    channels_svg = '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="6"/><polygon points="6.6,5.5 11,8 6.6,10.5" fill="currentColor" stroke="none"/></svg>'
    share_svg = '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9.5 2.5H4.5A1.5 1.5 0 0 0 3 4v8a1.5 1.5 0 0 0 1.5 1.5h7A1.5 1.5 0 0 0 13 12V6z"/><polyline points="9.5 2.5 9.5 6 13 6"/></svg>'
    revoke_total = inter.get("revoke_total", 0) or 0
    alm_sub = (
        f"有 {revoke_total:,} 句话刚发出去就反悔了，好在屏幕对面都是熟人。"
        if revoke_total >= 20 else "每一次通话、转发与撤回，都是文字之外的真实温度。"
    )

    tiles = [
        f'<div class="alm-tile reveal"><div class="alm-head-row"><span class="a-k">手滑撤回</span><span class="wx-mini-revoke">撤回了一条消息</span></div><div class="a-v coral"><span class="roll-num" data-target="{esc(revoke_total)}">{esc(format(revoke_total, ","))}</span></div><div class="a-s">其中你自己撤回了 <span class="count" data-target="{esc(inter.get("revoke_self", 0))}">0</span> 次</div></div>',
        f'<div class="alm-tile reveal"><div class="alm-head-row"><span class="a-k">引用回复</span><span class="wx-blue-chip">{quote_svg} 引用</span></div><div class="a-v teal"><span class="roll-num" data-target="{esc(inter.get("quote_total", 0))}">{esc(format(inter.get("quote_total", 0), ","))}</span></div><div class="a-s">字字有回音，接梗不停歇</div></div>',
        f'<div class="alm-tile reveal"><div class="alm-head-row"><span class="a-k">语音 / 视频通话</span><span class="wx-voice-chip">{voice_svg} 通话</span></div><div class="a-v berry"><span class="roll-num" data-target="{esc(inter.get("voip_total", 0))}">{esc(format(inter.get("voip_total", 0), ","))}</span></div><div class="a-s">有些话，还是听见声音更好</div></div>',
        f'<div class="alm-tile reveal"><div class="alm-head-row"><span class="a-k">转账与红包</span><span class="wx-rp-chip">{rp_svg} 心意</span></div><div class="a-v"><span class="roll-num" data-target="{esc(money_sum)}">{esc(format(money_sum, ","))}</span></div><div class="a-s">{esc(inter.get("transfer_count", 0))} 笔转账 · {esc(inter.get("redpacket_count", 0))} 个红包</div></div>',
        f'<div class="alm-tile reveal"><div class="alm-head-row"><span class="a-k">视频号 & 小程序</span><span class="wx-green-chip">{channels_svg} 种草</span></div><div class="a-v coral"><span class="roll-num" data-target="{esc(share_sum)}">{esc(format(share_sum, ","))}</span></div><div class="a-s">{esc(format(inter.get("channels_count", 0), ","))} 视频号 · {esc(format(inter.get("miniprogram_count", 0), ","))} 小程序</div></div>',
        f'<div class="alm-tile reveal"><div class="alm-head-row"><span class="a-k">文章 / 文件 / 定位</span><span class="wx-blue-chip">{share_svg} 分享</span></div><div class="a-v teal"><span class="roll-num" data-target="{esc(other_sum)}">{esc(format(other_sum, ","))}</span></div><div class="a-s">{esc(format(inter.get("link_count", 0), ","))} 链接 · {esc(format(inter.get("file_count", 0), ","))} 文件 · {esc(inter.get("location_count", 0))} 定位</div></div>',
    ]

    award_specs = [
        ("年度手滑撤回王", inter.get("top_revoker"), "次撤回"),
        ("年度煲电话粥搭子", inter.get("top_voip_friend"), "次通话"),
        ("年度种草分享狂魔", inter.get("top_sharer"), "次分享"),
        ("经济往来最密切", inter.get("top_money_friend"), "次红包转账"),
    ]
    award_cards = []
    for role, item, unit in award_specs:
        if not item or len(award_cards) >= 3:
            continue
        award_cards.append(
            f'<div class="award-card reveal"{_friend_trigger_attrs(item.get("id"), profiles)}>'
            f'<div class="award-left">{_avatar_html(item.get("avatar"), item["name"], "av-md")}'
            f'<div><div class="a-role">{esc(role)}</div><div class="a-name">{esc(item["name"])}</div></div></div>'
            f'<div class="a-stat"><span class="count" data-target="{esc(item["count"])}">0</span><small>{esc(unit)}</small></div>'
            "</div>"
        )
    awards_html = f'<div class="fun-awards">{"".join(award_cards)}</div>' if award_cards else ""

    return f"""
<section class="slide" data-label="彩蛋" data-chapter="我的朋友圈">
  <div class="glow sun" style="width:40vw;height:40vw;bottom:-12vw;right:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">{esc(annual.get("year", "2026"))} 互动行为图鉴</div>
    <h2 class="reveal">除了打字，你们还这样交流</h2>
    <p class="lead reveal" style="margin-bottom:.75rem;">{esc(alm_sub)}</p>
    <div class="almanac-grid">
      {''.join(tiles)}
    </div>
    {awards_html}
  </div>
</section>"""


def _slide_trends(annual):
    trends = (annual or {}).get("relationship_trends") or {}
    cards_data = trends.get("cards") or []
    if not cards_data:
        return ""
    profiles = annual.get("friend_profiles") or {}
    year = annual.get("year", "2026")
    nf_cnt = annual.get("new_friends_count") or 0
    counts = trends.get("counts") or {}

    cards_html = []
    for item in cards_data[:6]:
        cat = item.get("category", "steady")
        b_cls = TREND_BADGE_CLASS.get(cat, "tb-steady")
        stroke = TREND_STROKE.get(cat, "#07c160")
        av = _avatar_html(item.get("avatar"), item.get("name"), "av-sm")
        spark = _sparkline_svg(item.get("monthly"), stroke=stroke)
        cards_html.append(
            f'<div class="trend-card reveal"{_friend_trigger_attrs(item.get("id"), profiles)}>'
            '<div class="trend-head">'
            f'<div class="trend-who">{av}<span class="trend-nm">{esc(item.get("name", ""))}</span></div>'
            f'<span class="trend-badge {b_cls}">{esc(item.get("badge", ""))}</span>'
            "</div>"
            f'<div class="spark-wrap">{spark}<div class="spark-axis"><span>1月</span><span>6月</span><span>12月</span></div></div>'
            f'<div class="trend-sub">{esc(item.get("summary", ""))}</div>'
            "</div>"
        )

    pills = []
    if nf_cnt > 0:
        pills.append(f'<span class="media-pill accent">今年新增 <b><span class="count" data-target="{esc(nf_cnt)}">0</span></b> 位新朋友</span>')
    if counts.get("steady"):
        pills.append(f'<span class="media-pill">全年稳定联系 <b>{esc(counts["steady"])}</b> 人</span>')
    if counts.get("rising"):
        pills.append(f'<span class="media-pill">越聊越多 <b>{esc(counts["rising"])}</b> 人</span>')
    if counts.get("reconnected"):
        pills.append(f'<span class="media-pill">重新联系 <b>{esc(counts["reconnected"])}</b> 人</span>')
    foot_pills = f'<div class="fun-strip reveal" style="margin-top:clamp(.65rem,1.6vh,1.1rem);">{"".join(pills)}</div>' if pills else ""

    return f"""
<section class="slide" data-label="变化" data-chapter="我的朋友圈">
  <div class="glow coral" style="width:40vw;height:40vw;top:-12vw;left:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">{esc(year)} 关系变化轨迹</div>
    <h2 class="reveal">有人一直在线，也有人越聊越近</h2>
    <div class="trend-grid">
      {''.join(cards_html)}
    </div>
    {foot_pills}
  </div>
</section>"""


def _sparkle_layer():
    specs = [
        (8, 6, "#07c160", 7.2, 0.2, 14, 0.34),
        (19, 8, "#95ec69", 8.6, 1.4, -18, 0.42),
        (31, 5, "#ffc300", 6.8, 2.6, 12, 0.30),
        (44, 7, "#07c160", 9.0, 0.8, -14, 0.28),
        (58, 6, "#95ec69", 7.5, 3.1, 20, 0.36),
        (71, 8, "#ffc300", 8.2, 1.9, -16, 0.28),
        (83, 5, "#07c160", 6.9, 0.5, 10, 0.34),
        (92, 7, "#95ec69", 8.8, 2.3, -12, 0.36),
        (26, 6, "#07c160", 9.4, 4.0, 16, 0.26),
        (65, 6, "#95ec69", 7.8, 4.7, -14, 0.30),
    ]
    dots = "".join(
        f'<i class="sp-dot" style="left:{x}%;--sz:{sz}px;--sc:{col};--sd:{dur}s;--sdl:{dl}s;--sx:{dx}px;--so:{op}"></i>'
        for x, sz, col, dur, dl, dx, op in specs
    )
    return f'<div class="sparkle-layer" aria-hidden="true">{dots}</div>'


def _slide_persona(overview, annual):
    if not annual or not annual.get("persona"):
        return ""
    p = annual["persona"]
    year = annual.get("year", "2026")
    stamps = "".join(f'<span class="stamp">#{esc(s)}</span>' for s in (p.get("stamps") or []))
    total = overview.get("total_messages", 0) or 0
    active_days = annual.get("active_days", 0) or 0
    self_av = annual.get("self_avatar")
    av_el = _avatar_html(self_av, "我", "av-lg") if self_av else ""
    return f"""
<section class="slide" data-label="签文" data-chapter="年度珍藏">
  {_sparkle_layer()}
  <div class="glow coral" style="width:44vw;height:44vw;bottom:-12vw;left:-10vw;"></div>
  <div class="glow sun" style="width:34vw;height:34vw;top:-8vw;right:-6vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">{esc(year)} 年度社交人设签文</div>
    <div class="persona-wrap reveal">
      <div class="persona-card">
        <div class="persona-head">
          {av_el}
          <div>
            <div class="year-badge" style="margin-bottom:.35rem;">{esc(year)} · 微信年度人设</div>
            <div class="persona-title">{esc(p.get("title", ""))}</div>
          </div>
        </div>
        <p class="persona-quote">{esc(p.get("quote", ""))}</p>
        <div class="stamp-row">{stamps}</div>
        <div style="margin-top:1.2rem;padding-top:.9rem;border-top:1px dashed var(--line);display:flex;flex-wrap:wrap;gap:1.2rem;font-size:var(--small-size);color:var(--ink-soft);">
          <span>全年 <b><span class="count" data-target="{esc(total)}">0</span></b> 条消息</span>
          <span>活跃 <b><span class="count" data-target="{esc(active_days)}">0</span></b> 天</span>
          <span>MBTI 倾向 <b>{esc(p.get("mbti_hint", "----"))}</b></span>
        </div>
      </div>
    </div>
    <div class="btn-row reveal" style="margin-top:clamp(.8rem,2vh,1.25rem);">
      <button type="button" class="btn solid" data-export-poster="1">生成小红书 / 朋友圈分享图</button>
    </div>
  </div>
</section>"""


def _slide_structure(overview, annual=None):
    annual = annual or {}
    private = overview.get("private_message_count", 0) or 0
    group = overview.get("group_message_count", 0) or 0
    total = overview.get("total_messages", 0) or 0
    text = overview.get("text_messages", 0) or 0
    avg_len = overview.get("avg_message_length", 0) or 0
    pm_total = (private + group) or 1
    private_pct = round(private / pm_total * 100, 1)
    group_pct = round(100.0 - private_pct, 1)
    text_pct = (text / total * 100) if total else 0

    circ = 351.86
    priv_dash = circ * (private / pm_total)
    grp_dash = circ - priv_dash

    self_msgs = annual.get("self_messages") or 0
    other_msgs = max(total - self_msgs, 0) if self_msgs else 0
    ratio_html = ""
    if self_msgs > 0 and total > 0:
        sp = round(self_msgs / total * 100, 1)
        op = round(100.0 - sp, 1)
        ratio_html = (
            "<div>"
            '<div class="dl-top" style="margin-bottom:4px;"><span>我发出的 vs 别人发来的</span></div>'
            '<div class="ratio-bar">'
            f'<div class="me" style="--w:{sp}%"></div>'
            f'<div class="ta" style="--w:{op}%"></div>'
            "</div>"
            f'<div class="ratio-meta"><span>我发出 {esc(format(self_msgs, ","))} ({sp}%)</span>'
            f'<span>收到 {esc(format(other_msgs, ","))} ({op}%)</span></div>'
            "</div>"
        )

    # Complete 100% message type breakdown (sums to total_messages, including "其他")
    tb = annual.get("type_breakdown") or []
    if tb:
        type_items = [(it["name"], it["count"], it["color"]) for it in tb if it.get("count", 0) > 0]
    else:
        type_items = [
            ("纯文本", text, "#07c160"),
            ("其他", max(total - text, 0), "#576b95"),
        ]

    max_t = max((c for _, c, _ in type_items), default=1) or 1
    type_rows = ""
    for idx, (nm, cnt, col) in enumerate(type_items[:6]):
        w = max(round(cnt / max_t * 100, 1), 4.0) if cnt > 0 else 0.0
        delay = f"{0.08 * idx:.2f}s"
        type_rows += (
            f'<div class="type-row"><span class="type-nm">{esc(nm)}</span>'
            f'<div class="type-trk"><div class="type-fl" style="--w:{w}%;--td:{delay};background:{col}"></div></div>'
            f'<span class="type-val"><span class="count" data-target="{esc(cnt)}">0</span></span></div>'
        )

    heading = "私聊为主，群聊为辅" if private >= group else "群聊热络，私聊走心"
    return f"""
<section class="slide" data-label="结构" data-chapter="我的表达">
  <div class="glow coral" style="width:36vw;height:36vw;top:-10vw;right:-8vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">消息结构</div>
    <h2 class="reveal">{esc(heading)}</h2>
    <div class="struct-grid">
      <div class="struct-card reveal">
        <div class="donut-row">
          <svg class="donut-svg" viewBox="0 0 140 140">
            <circle cx="70" cy="70" r="56" fill="none" stroke="var(--line)" stroke-width="18"/>
            <circle class="donut-seg anim-grp" cx="70" cy="70" r="56" stroke="#576b95"
              stroke-dasharray="{grp_dash:.1f} {circ:.1f}" style="--c:{circ:.1f};--to:{-priv_dash:.1f}"
              transform="rotate(-90 70 70)"/>
            <circle class="donut-seg anim-priv" cx="70" cy="70" r="56" stroke="#07c160"
              stroke-dasharray="{priv_dash:.1f} {circ:.1f}" style="--c:{circ:.1f}"
              transform="rotate(-90 70 70)"/>
            <text x="70" y="67" text-anchor="middle" fill="var(--ink)" font-size="18" font-weight="800">{private_pct:.0f}%</text>
            <text x="70" y="84" text-anchor="middle" fill="var(--ink-faint)" font-size="11">私聊占比</text>
          </svg>
          <div class="donut-legend">
            <div class="dl-item">
              <div class="dl-top"><span><i class="legend-dot" style="background:#07c160"></i>私聊消息</span><span>{private_pct}%</span></div>
              <div class="dl-val"><span class="roll-num" data-target="{esc(private)}">{esc(format(private, ","))}</span></div>
            </div>
            <div class="dl-item">
              <div class="dl-top"><span><i class="legend-dot" style="background:#576b95"></i>群聊消息</span><span>{group_pct}%</span></div>
              <div class="dl-val"><span class="roll-num" data-target="{esc(group)}">{esc(format(group, ","))}</span></div>
            </div>
          </div>
        </div>
        {ratio_html}
      </div>
      <div class="struct-card reveal">
        <div class="dl-top" style="font-weight:700;color:var(--ink);"><span>消息形态分布</span></div>
        <div class="type-list">{type_rows}</div>
        <div class="struct-foot">
          <span>纯文本占比 <b><span class="count" data-target="{text_pct:.1f}">0</span>%</b></span>
          <span>平均每条 <b><span class="count" data-target="{_num(round(avg_len, 1))}">0</span></b> 字</span>
        </div>
      </div>
    </div>
  </div>
</section>"""


def _slide_mbti(overview, mbti):
    mbti_type = overview.get("mbti_type") or mbti.get("mbti_type") or "----"
    dims = mbti.get("dimensions", {}) or {}
    rows = ""
    for key in ("EI", "SN", "TF", "JP"):
        dim = dims.get(key)
        if not dim:
            continue
        letter = dim.get("letter", "-")
        label = dim.get("label", "")
        desc = LETTER_DESC.get(letter, "")
        width = round((dim.get("confidence", 0) or 0) * 100)
        suffix = f"{esc(label)} · {esc(desc)}" if desc else esc(label)
        rows += (
            f'<div class="dim"><span class="letter">{esc(letter)}</span>'
            f'<div class="track"><div class="fill" style="--w:{width}%"></div></div>'
            f'<span class="label">{suffix}</span></div>'
        )
    if not rows:
        rows = '<div class="label">数据不足</div>'
    return f"""
<section class="slide" data-label="人格" data-chapter="我的表达">
  <div class="glow berry" style="width:42vw;height:42vw;bottom:-14vw;right:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">人格画像</div>
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:clamp(1.5rem,5vw,4rem);">
      <div class="reveal" style="flex:0 0 auto;">
        <div class="mbti-type">{esc(mbti_type)}</div>
        <div class="cap" style="color:var(--ink-soft);margin-top:.4rem;">基于你发出的消息反推</div>
      </div>
      <div class="dims reveal" style="flex:1 1 320px;">
        {rows}
      </div>
    </div>
  </div>
</section>"""


def _slide_emotion(emotion):
    dist = emotion.get("emotion_distribution", {}) or {}
    total = sum(v or 0 for v in dist.values())
    if total == 0:
        body = '<p class="lead reveal">这段时间的文本太少，还看不出情绪结构。</p>'
    else:
        rows = ""
        for key, label, color in EMOTION_ROWS:
            value = dist.get(key, 0) or 0
            if value == 0 and key in ("anxious", "angry"):
                continue
            width = _safe_pct(value, total)
            rows += (
                f'<div class="emo reveal"><span>{esc(label)}</span>'
                f'<div class="track"><div class="fill" style="--w:{width:.1f}%;background:{color}"></div></div>'
                f'<span class="v"><span class="count" data-target="{esc(value)}">0</span></span></div>'
            )
        body = f'<div class="emo-list">{rows}</div>'
    return f"""
<section class="slide" data-label="情绪" data-chapter="我的表达">
  <div class="glow teal" style="width:38vw;height:38vw;top:-12vw;left:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">情绪底色</div>
    <h2 class="reveal">表达里的情绪结构</h2>
    {body}
  </div>
</section>"""


def _render_phrase_rows(items):
    if not items:
        return '<div class="pm-row"><span class="pm-rk">--</span><span class="pm-txt">暂无明显高频短句</span><span class="pm-bar-trk"></span><span class="pm-cnt"></span></div>'
    top = max((it.get("count", 0) or 0) for it in items) or 1
    out = ""
    for idx, it in enumerate(items[:10]):
        txt = it.get("text", "")
        cnt = it.get("count", 0) or 0
        if not txt:
            continue
        w = max(round(cnt / top * 100, 1), 10.0)
        cls = " top3" if idx < 3 else ""
        delay = f"{0.04 * idx:.2f}s"
        out += (
            f'<div class="pm-row{cls}">'
            f'<span class="pm-rk">{idx + 1:02d}</span>'
            f'<span class="pm-txt" title="{esc(txt)}">{esc(txt)}</span>'
            f'<span class="pm-bar-trk"><span class="pm-bar-fl" style="--w:{w}%;--pd:{delay}"></span></span>'
            f'<span class="pm-cnt">×<span class="count" data-target="{esc(cnt)}">0</span></span>'
            "</div>"
        )
    return out


def _slide_phrases(speech, annual=None):
    annual = annual or {}
    self_phrases = (annual.get("self_top_phrases") or [])[:10]
    inbound_phrases = (annual.get("inbound_top_phrases") or [])[:10]

    if not self_phrases:
        self_phrases = (speech.get("top_terms") or [])[:10]

    haha = annual.get("haha_count") or 0
    longest_haha = annual.get("longest_haha") or 0
    haha_note = ""
    if haha > 0:
        extra = f"，最长一次连发了 {longest_haha} 个「哈」" if longest_haha >= 3 else ""
        haha_note = f'<div class="fun-strip reveal" style="margin-top:clamp(.65rem,1.6vh,1.1rem);"><span class="media-pill accent">快乐指数：今年发了 <b><span class="count" data-target="{esc(haha)}">0</span></b> 次「哈哈」{esc(extra)}</span></div>'

    if inbound_phrases:
        body = (
            '<div class="phrase-mirror">'
            '<div class="pm-col reveal">'
            '<div class="pm-head"><span class="pm-title">我最爱说的 TOP 10</span><span class="pm-sub">你发出的高频短句</span></div>'
            f'<div class="pm-list">{_render_phrase_rows(self_phrases)}</div>'
            "</div>"
            '<div class="pm-col inbound reveal">'
            '<div class="pm-head"><span class="pm-title">别人最爱给我发的 TOP 10</span><span class="pm-sub">私聊收到的高频短句</span></div>'
            f'<div class="pm-list">{_render_phrase_rows(inbound_phrases)}</div>'
            "</div>"
            "</div>"
        )
        heading = "你最爱说的 10 句话，和大家最爱发给你的"
    else:
        size_classes = ["lg", "lg", "md", "md", "sm", "sm", "sm", "sm", "sm", "sm"]
        pills = ""
        for idx, term in enumerate(self_phrases):
            text = term.get("text", "")
            count = term.get("count", 0)
            if not text:
                continue
            cls = size_classes[idx] if idx < len(size_classes) else "sm"
            pills += f'<span class="term {cls}">{esc(text)} <span class="c">×{esc(count)}</span></span>'
        if not pills:
            pills = '<span class="term lg">暂无明显高频表达</span>'
        body = f'<div class="terms reveal">{pills}</div>'
        heading = "你最爱说的几句话"

    return f"""
<section class="slide" data-label="口头禅" data-chapter="我的表达">
  <div class="glow sun" style="width:40vw;height:40vw;bottom:-12vw;right:-8vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">语言风格 · 双向口头禅 TOP 10</div>
    <h2 class="reveal">{esc(heading)}</h2>
    {body}
    {haha_note}
  </div>
</section>"""


def _slide_friend_phrases(annual):
    friends = (annual or {}).get("top_friends_phrases") or []
    if not friends:
        return ""
    profiles = annual.get("friend_profiles") or {}
    cards = []
    for item in friends[:6]:
        av = _avatar_html(item.get("avatar"), item["name"], "av-md")
        phrases = (item.get("phrases") or [])[:5]
        pills = ""
        for idx, ph in enumerate(phrases):
            cls = " first" if idx == 0 else ""
            pills += (
                f'<span class="fp-pill{cls}" title="{esc(ph["text"])}">'
                f'<span class="t">{esc(ph["text"])}</span>'
                f'<b>×{esc(format(ph["count"], ","))}</b>'
                "</span>"
            )
        cards.append(
            f'<div class="fp-card reveal"{_friend_trigger_attrs(item.get("id"), profiles)}>'
            '<div class="fp-head">'
            f'<div class="fp-who">{av}<span class="fp-name">{esc(item["name"])}</span></div>'
            f'<span class="fp-meta">互动 <span class="count" data-target="{esc(item["total"])}">0</span> ›</span>'
            "</div>"
            f'<div class="fp-body"><div class="fp-pills">{pills}</div></div>'
            "</div>"
        )
    return f"""
<section class="slide" data-label="TA语录" data-chapter="我的表达">
  <div class="glow teal" style="width:40vw;height:40vw;top:-12vw;left:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">专属语录 · 听见 TA 们的口头禅</div>
    <h2 class="reveal">对话最多的 {esc(len(cards))} 个人，最爱对你发什么</h2>
    <div class="fp-grid">
      {''.join(cards)}
    </div>
  </div>
</section>"""


def _rank_rows(items, fill_style="", avatar_map=None):
    if not items:
        return '<div class="row"><span class="nm">暂无数据</span></div>'
    top = max((v or 0) for _, v in items) or 1
    out = ""
    for name, value in items:
        width = round((value or 0) / top * 100)
        if avatar_map is not None:
            av = _avatar_html(avatar_map.get(name), name, "av-sm")
            name_html = f'<span class="rank-name-wrap">{av}<span class="nm">{esc(name)}</span></span>'
        else:
            name_html = f'<span class="nm">{esc(name)}</span>'
        out += (
            f'<div class="row">{name_html}'
            f'<span class="v"><span class="count" data-target="{esc(value)}">0</span></span>'
            f'<div class="track"><div class="fill" style="--w:{width}%{fill_style}"></div></div></div>'
        )
    return out


def _slide_relationship(daily, annual=None):
    annual = annual or {}
    contacts = [(n, c) for n, c in (daily.get("top_contacts") or [])][:5]
    hours = [(f"{int(h):02d}:00", c) for h, c in (daily.get("top_hours") or [])][:5]
    av_map = annual.get("top_contacts_avatars") or {}
    top_groups = (annual.get("top_groups") or [])[:5]
    detailed_contacts = (annual.get("top_contacts_detailed") or [])[:5]
    profiles = annual.get("friend_profiles") or {}
    top5_share = annual.get("top5_private_share_pct") or 0

    if top_groups and detailed_contacts:
        top_c = max((c.get("count", 0) for c in detailed_contacts), default=1) or 1
        c_rows = ""
        for idx, c in enumerate(detailed_contacts):
            cid = c.get("id")
            nm = c.get("name", "")
            val = c.get("count", 0) or 0
            days = c.get("days", 0) or 0
            w = max(round(val / top_c * 100, 1), 6.0)
            av = _avatar_html(c.get("avatar"), nm, "av-md")
            trig = _friend_trigger_attrs(cid, profiles)
            click_cls = " clickable" if trig else ""
            c_rows += (
                f'<div class="wx-list-row{click_cls}"{trig}>'
                f'<span class="wx-av-box">{av}<span class="wx-red-dot">{idx + 1}</span></span>'
                f'<div class="wx-list-mid"><div class="wx-list-nm-row"><span class="wx-list-nm">{esc(nm)}</span><span class="wx-list-sub">{esc(days)} 天</span></div>'
                f'<div class="wx-list-bar"><div class="wx-list-fl" style="--w:{w}%"></div></div></div>'
                f'<span class="wx-list-cnt"><span class="count" data-target="{esc(val)}">0</span></span>'
                "</div>"
            )

        top_g = max((g.get("count", 0) for g in top_groups), default=1) or 1
        g_rows = ""
        for g in top_groups:
            gnm = g.get("name", "")
            gval = g.get("count", 0) or 0
            gself = g.get("self_count", 0) or 0
            w = max(round(gval / top_g * 100, 1), 6.0)
            av = _avatar_html(g.get("avatar"), gnm, "av-md")
            self_txt = f"我发 {gself:,}" if gself > 0 else "仅潜水"
            g_rows += (
                '<div class="wx-list-row">'
                f'<span class="wx-av-box">{av}</span>'
                f'<div class="wx-list-mid"><div class="wx-list-nm-row"><span class="wx-list-nm">{esc(gnm)}</span><span class="wx-list-sub">{esc(self_txt)}</span></div>'
                f'<div class="wx-list-bar"><div class="wx-list-fl grp" style="--w:{w}%"></div></div></div>'
                f'<span class="wx-list-cnt"><span class="count" data-target="{esc(gval)}">0</span></span>'
                "</div>"
            )

        priv_sub = f"占全部私聊 {top5_share}%" if top5_share else ""
        body = (
            '<div class="two-col" style="max-width:1000px;width:100%;gap:clamp(1rem,2.5vw,1.8rem);">'
            '<div class="wx-list-card reveal">'
            f'<div class="wx-list-hdr"><span>私聊亲密榜 TOP 5</span><span class="sub">{esc(priv_sub)}</span></div>'
            f"{c_rows}</div>"
            '<div class="wx-list-card reveal">'
            '<div class="wx-list-hdr"><span>最热闹群聊 TOP 5</span><span class="sub">总量 / 我的发言</span></div>'
            f"{g_rows}</div>"
            "</div>"
        )
        heading = "常聊的好友，与最热闹的群"
    else:
        body = (
            '<div class="two-col">'
            '<div class="reveal"><div class="col-h">最常聊的人</div>'
            f'<div class="rank">{_rank_rows(contacts, avatar_map=av_map)}</div></div>'
            '<div class="reveal"><div class="col-h">最活跃时段</div>'
            f'<div class="rank">{_rank_rows(hours, fill_style=";background:var(--teal)")}</div></div>'
            "</div>"
        )
        heading = "和谁聊得多，几点最活跃"

    return f"""
<section class="slide" data-label="关系" data-chapter="我的朋友圈">
  <div class="glow coral" style="width:38vw;height:38vw;top:20%;right:-12vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">微信对话榜</div>
    <h2 class="reveal">{esc(heading)}</h2>
    {body}
  </div>
</section>"""


def _slide_followups(customer, annual=None):
    # In personal annual report mode, CRM follow-ups are replaced by Relationship Change Trajectories
    if annual:
        return ""
    all_pending = customer.get("pending_followups") or []
    pending = all_pending[:3]
    total = len(all_pending)
    cards = ""
    for item in pending:
        who = item.get("contact_name", "")
        score = item.get("opportunity_score", 0)
        follow = item.get("pending_followup", {}) or {}
        raw_quote = " ".join(str(follow.get("content", "") or "").split())
        quote = (raw_quote[:76] + "…") if len(raw_quote) > 76 else raw_quote
        labels = follow.get("labels", []) or []
        tags = "".join(
            f'<span class="tag {FOLLOWUP_TAG_CLASS.get(lbl, "")}">{esc(lbl)}</span>'
            for lbl in labels[:4]
        )
        cards += (
            '<div class="card-follow reveal">'
            '<div class="cf-head">'
            f'<span class="who" title="{esc(who)}">{esc(who)}</span>'
            f'<span class="score"><span class="count" data-target="{esc(score)}">0</span></span></div>'
            f'<p class="quote" title="{esc(raw_quote)}">"{esc(quote)}"</p>'
            f'<div class="tags">{tags}</div>'
            "</div>"
        )
    if not cards:
        title = "暂时没有待跟进的人"
        cards = '<div class="card-follow reveal"><p class="quote">这段时间没有检测到明显的待跟进信号。</p></div>'
    elif total > len(pending):
        title = f"{total} 个人正等你回话，先看这 {len(pending)} 个"
    else:
        title = f"{total} 个人，正等你回话"
    return f"""
<section class="slide" data-label="待跟进" data-chapter="对话跟进">
  <div class="glow berry" style="width:44vw;height:44vw;top:-14vw;left:-10vw;"></div>
  <div class="slide-content">
    <div class="kicker reveal">未完待续的对话</div>
    <h2 class="reveal">{esc(title)}</h2>
    <div class="cards">
      {cards}
    </div>
  </div>
</section>"""


def _slide_farewell(overview=None, annual=None):
    annual = annual or {}
    overview = overview or {}
    if not annual:
        return ""
    year = annual.get("year") or "2026"
    try:
        next_year = str(int(year) + 1)
    except ValueError:
        next_year = "明年"
    total = overview.get("total_messages", 0) or 0
    active_days = annual.get("active_days", 0) or 0
    chats = overview.get("active_chat_count", 0) or 0
    self_av = annual.get("self_avatar")
    av_lg = _avatar_html(self_av, "我", "av-lg") if self_av else ""
    av_md = _avatar_html(self_av, "我", "av-md")
    wx_icon_av = (
        '<span class="av av-md" style="background:#07c160;border:none;display:inline-grid;place-items:center;">'
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="#fff"><path d="M8.5 4C4.9 4 2 6.5 2 9.6c0 1.8 1 3.4 2.5 4.4l-.6 2.1 2.2-1.1c.8.2 1.6.3 2.4.3.3 0 .6 0 .9-.1-.2-.6-.3-1.2-.3-1.8 0-3 2.8-5.4 6.3-5.4.3 0 .6 0 .9.1C15.6 5.7 12.3 4 8.5 4zm7.4 5.2c-3 0-5.4 2-5.4 4.5s2.4 4.5 5.4 4.5c.7 0 1.3-.1 1.9-.3l1.8.9-.5-1.7c1.3-.8 2.2-2.1 2.2-3.4 0-2.5-2.4-4.5-5.4-4.5z"/></svg>'
        "</span>"
    )
    return f"""
<section class="slide" data-label="尾声" data-chapter="年度珍藏">
  {_sparkle_layer()}
  <div class="slide-content">
    <div class="kicker reveal">{esc(year)} 尾声 · 存档已封存</div>
    <h2 class="reveal">谢谢这一年，屏幕对面的每一次回应</h2>
    <div class="farewell-grid">
      <div class="fw-card reveal">
        <div class="fw-user">
          {av_lg}
          <div>
            <div class="fw-user-t">{esc(year)} 年度微信存档</div>
            <div class="fw-user-s">{esc(f"{annual.get('start_date', '').replace('-', '.')} – {annual.get('end_date', '').replace('-', '.')}" if annual.get("start_date") and annual.get("end_date") else "WeMemo · 微信年度报告")}</div>
          </div>
        </div>
        <div class="fw-metrics">
          <div class="fw-m"><div class="fw-m-v"><span class="count" data-target="{esc(total)}">0</span></div><div class="fw-m-k">年度对话</div></div>
          <div class="fw-m"><div class="fw-m-v"><span class="count" data-target="{esc(active_days)}">0</span></div><div class="fw-m-k">活跃天数</div></div>
          <div class="fw-m"><div class="fw-m-v"><span class="count" data-target="{esc(chats)}">0</span></div><div class="fw-m-k">聊天窗口</div></div>
        </div>
        <div class="btn-row" style="margin-top:0;">
          <button type="button" class="btn solid" data-export-poster="1">生成小红书分享图</button>
          <button type="button" class="btn ghost" data-go-start="1">重温 {esc(year)} ↺</button>
        </div>
      </div>
      <div class="cover-chat-card reveal">
        <div class="cc-bar">
          <span>微信 · {esc(year)} → {esc(next_year)}</span>
          <span class="cc-dots">···</span>
        </div>
        <div class="cc-body">
          <div class="cc-time"><span class="wx-time-pill">{esc(year)} 年底</span></div>
          <div class="wx-msg-row">
            {wx_icon_av}
            <div class="wx-bubble other">这一年的喜怒哀乐都好好收进时光机了。</div>
          </div>
          <div class="wx-msg-row self">
            <div class="wx-bubble self">{esc(next_year)}，继续和重要的人保持联系！</div>
            {av_md}
          </div>
        </div>
        <div class="cc-input" aria-hidden="true">
          <span class="cc-input-dot"></span>
          <span class="cc-input-box"></span>
          <span class="cc-input-dot"></span>
        </div>
      </div>
    </div>
  </div>
</section>"""


def _slide_cta(annual=None):
    if annual:
        return ""
    return """
<section class="slide" data-label="开始" data-chapter="结束">
  <div class="slide-content">
    <div class="kicker reveal">轮到你了</div>
    <h1 class="reveal" style="font-size:clamp(1.9rem,6vw,4.2rem);">生成你自己的<br/>微信关系画像</h1>
    <div class="btn-row reveal">
      <button type="button" class="btn solid" data-go-start="1">回到开头 ↺</button>
    </div>
  </div>
</section>"""


def build_slides_html(payload):
    overview = payload.get("overview", {}) or {}
    sections = payload.get("sections", {}) or {}
    mbti = sections.get("mbti", {}) or {}
    emotion = sections.get("emotion", {}) or {}
    speech = sections.get("speech", {}) or {}
    daily = sections.get("daily", {}) or {}
    customer = sections.get("customer", {}) or {}
    annual = sections.get("annual", {}) or {}

    slides = "".join(part for part in [
        _slide_cover(overview, annual),
        _slide_overview(overview, annual),
        _slide_heatmap(annual),
        _slide_moments(annual),
        _slide_seasons(annual),
        _slide_weekly(annual),
        _slide_clock(annual),
        _slide_friends(annual),
        _slide_interactions(annual),
        _slide_relationship(daily, annual),
        _slide_trends(annual),
        _slide_structure(overview, annual),
        _slide_mbti(overview, mbti),
        _slide_emotion(emotion),
        _slide_phrases(speech, annual),
        _slide_friend_phrases(annual),
        _slide_followups(customer, annual),
        _slide_persona(overview, annual),
        _slide_farewell(overview, annual),
        _slide_cta(annual),
    ] if part)

    profiles_json = json.dumps(annual.get("friend_profiles") or {}, ensure_ascii=False).replace("</", "<\\/")
    self_chars = annual.get("self_char_count") or 0
    books = annual.get("little_prince_books") or 0
    start_d = annual.get("start_date")
    end_d = annual.get("end_date")
    poster_obj = {
        "year": annual.get("year") or "2026",
        "date_range": f"{start_d.replace('-', '.')} – {end_d.replace('-', '.')}" if start_d and end_d else "",
        "self_avatar": annual.get("self_avatar"),
        "persona_title": (annual.get("persona") or {}).get("title", ""),
        "persona_quote": (annual.get("persona") or {}).get("quote", ""),
        "stamps": (annual.get("persona") or {}).get("stamps") or [],
        "mbti": (annual.get("persona") or {}).get("mbti_hint") or overview.get("mbti_type") or "----",
        "total_messages": overview.get("total_messages", 0) or 0,
        "self_messages": annual.get("self_messages", 0) or 0,
        "active_days": annual.get("active_days") or overview.get("date_span_days") or 0,
        "longest_streak": (annual.get("streaks") or {}).get("longest_streak_days", 0) or 0,
        "active_chats": overview.get("active_chat_count", 0) or 0,
        "new_friends": annual.get("new_friends_count", 0) or 0,
        "chars_label": f"{self_chars / 10000:.1f} 万字" if self_chars >= 10000 else f"{self_chars:,} 字",
        "books_label": f"约等于 {books} 本《小王子》" if books >= 0.3 else "留下的每一句话",
        "chronotype": (annual.get("chronotype") or {}).get("title", "全天候在线搭子"),
        "peak_hour": f"{int(annual.get('peak_hour', 10)):02d}:00",
        "haha_count": annual.get("haha_count", 0) or 0,
        "emoji_count": (annual.get("media_counts") or {}).get("emoji", 0) or 0,
        "top_phrases": [x.get("text", "") for x in (annual.get("self_top_phrases") or [])[:4] if x.get("text")],
        "promo_url": "https://github.com/zlk1367702946/WeMemo",
    }
    poster_json = json.dumps(poster_obj, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="color-scheme" content="light dark" />
<script>try{{document.querySelector('meta[name="color-scheme"]').content=localStorage.getItem('wememo-color-scheme')??'light dark';}}catch(e){{}}</script>
<title>我的微信年度聊天报告 · WeMemo 微信年度报告</title>
<style>{SLIDES_CSS}</style>
</head>
<body>

<div class="progress-bar" id="progressBar"></div>
<div class="wx-top-brand">
  <svg viewBox="0 0 24 24" fill="#07c160" aria-hidden="true"><path d="M8.5 4C4.9 4 2 6.5 2 9.6c0 1.8 1 3.4 2.5 4.4l-.6 2.1 2.2-1.1c.8.2 1.6.3 2.4.3.3 0 .6 0 .9-.1-.2-.6-.3-1.2-.3-1.8 0-3 2.8-5.4 6.3-5.4.3 0 .6 0 .9.1C15.6 5.7 12.3 4 8.5 4zm7.4 5.2c-3 0-5.4 2-5.4 4.5s2.4 4.5 5.4 4.5c.7 0 1.3-.1 1.9-.3l1.8.9-.5-1.7c1.3-.8 2.2-2.1 2.2-3.4 0-2.5-2.4-4.5-5.4-4.5z"/></svg>
  <span>WeMemo · 微信年度报告</span>
</div>
<div class="top-right-bar">
  <button type="button" class="theme-btn" id="tocToggle" aria-expanded="false" aria-controls="tocPanel">目录</button>
  <button type="button" class="theme-btn" id="themeToggle">深色</button>
  <div class="slide-counter" id="slideCounter"></div>
</div>
<aside class="toc-panel" id="tocPanel" aria-label="章节目录"></aside>
<nav class="nav-dots" id="navDots" aria-label="幻灯片导航"></nav>
<button type="button" class="scroll-hint-btn" id="scrollHintBtn" aria-label="下一页">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <polyline points="6 7 12 13 18 7" class="chev-1"></polyline>
    <polyline points="6 13 12 19 18 13" class="chev-2"></polyline>
  </svg>
</button>
<main class="deck" id="slideDeck">
{slides}
</main>
<dialog class="wx-dialog" id="friendModal" closedby="any" aria-label="双人互动小档案">
  <div id="friendModalContent"></div>
</dialog>
<dialog class="wx-dialog poster-modal" id="posterModal" closedby="any" aria-labelledby="posterModalTitle">
  <div class="wx-modal-top">
    <div class="wx-modal-user">
      <div>
        <h1 class="wx-modal-name" id="posterModalTitle">分享海报</h1>
        <div class="wx-modal-span">隐藏好友姓名 · 附带推广二维码</div>
      </div>
    </div>
    <form method="dialog"><button type="submit" class="wx-modal-close" aria-label="关闭" autofocus>×</button></form>
  </div>
  <div class="wx-modal-body">
    <div class="poster-grid">
      <div class="poster-preview-wrap">
        <img id="posterPreviewImg" class="poster-preview-img" alt="分享图预览" />
      </div>
      <div class="poster-ctrl">
        <div class="poster-field">
          <label>画幅比例</label>
          <div class="seg-bar" role="group" aria-label="分享画幅切换">
            <button type="button" class="seg-btn active" data-poster-ratio="xhs">小红书 3:4</button>
            <button type="button" class="seg-btn" data-poster-ratio="moments">朋友圈 9:16</button>
          </div>
        </div>
        <label class="poster-check">
          <input type="checkbox" id="posterQrEnable" checked />
          <span>附带推广二维码</span>
        </label>
        <div class="poster-field">
          <label for="posterQrUrl">二维码链接</label>
          <input type="text" id="posterQrUrl" class="poster-url-input" placeholder="https://github.com/..." />
        </div>
        <button type="button" class="btn solid" id="posterDownloadBtn" style="justify-content:center;">保存高清 PNG</button>
      </div>
    </div>
  </div>
</dialog>
<script type="application/json" id="friendProfilesData">{profiles_json}</script>
<script type="application/json" id="posterData">{poster_json}</script>
<script>{SLIDES_JS}</script>
</body>
</html>
"""
