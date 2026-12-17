#!/usr/bin/env python3
"""Pure WeChat WeUI local wizard HTML page for WeMemo (zero external dependencies)."""

WIZARD_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta name="color-scheme" content="light dark" />
<script>try{document.querySelector('meta[name="color-scheme"]').content=localStorage.getItem('wememo-color-scheme')??'light dark';}catch(e){}</script>
<title>WeMemo · 微信年度报告</title>
<style>
:root {
  color-scheme: light dark;
  --bg: light-dark(#ededed, #111111);
  --bg-2: light-dark(#f7f7f7, #191919);
  --card: light-dark(#ffffff, #222222);
  --ink: light-dark(rgba(0, 0, 0, 0.90), rgba(255, 255, 255, 0.90));
  --ink-soft: light-dark(rgba(0, 0, 0, 0.56), rgba(255, 255, 255, 0.58));
  --ink-faint: light-dark(rgba(0, 0, 0, 0.36), rgba(255, 255, 255, 0.36));
  --green: #07c160;
  --green-soft: rgba(7, 193, 96, 0.11);
  --bubble: light-dark(#95ec69, #286e46);
  --bubble-ink: light-dark(#111111, rgba(255, 255, 255, 0.94));
  --blue: light-dark(#576b95, #7d90a9);
  --orange: #fa9d3b;
  --red: #fa5151;
  --line: light-dark(rgba(0, 0, 0, 0.08), rgba(255, 255, 255, 0.09));
  --font: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", "Microsoft YaHei", sans-serif;
  --font-num: "SF Pro Display", -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif;
  accent-color: var(--green);
}
:root:has(> head > meta[name="color-scheme"][content="dark"]) { color-scheme: dark; }
:root:has(> head > meta[name="color-scheme"][content="light"]) { color-scheme: light; }

* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font);
  -webkit-font-smoothing: antialiased;
  min-height: 100vh;
  padding: 28px 16px 56px;
}
.shell { max-width: 820px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }

.topbar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
.brand { display: flex; align-items: center; gap: 11px; }
.brand-icon {
  width: 38px; height: 38px; border-radius: 10px; background: var(--green);
  display: grid; place-items: center; box-shadow: 0 4px 12px rgba(7,193,96,.24);
}
.brand-t { font-size: 18px; font-weight: 800; color: var(--ink); }
.brand-s { font-size: 12px; color: var(--ink-soft); margin-top: 1px; }
.top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  border-radius: 8px; padding: 8px 14px; font-size: 13.5px; font-weight: 600;
  cursor: pointer; border: 1px solid var(--line); background: var(--card); color: var(--ink);
  transition: transform .15s ease, border-color .15s ease, filter .15s ease;
  text-decoration: none;
}
.btn:hover:not(:disabled) { border-color: var(--green); color: var(--green); transform: translateY(-1px); }
.btn.primary {
  background: var(--green); color: #fff; border-color: transparent;
  box-shadow: 0 6px 18px rgba(7,193,96,.24); padding: 11px 22px; font-size: 15px;
}
.btn.primary:hover:not(:disabled) { filter: brightness(1.05); color: #fff; }
.btn.soft { background: var(--green-soft); color: var(--green); border-color: transparent; }
.btn:disabled { opacity: .5; cursor: not-allowed; transform: none; }

.card {
  background: var(--card); border: 1px solid var(--line); border-radius: 14px;
  padding: 18px 20px; box-shadow: 0 2px 10px rgba(0,0,0,.035);
}
.card-h { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.card-title { font-size: 15px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
.step-num {
  width: 22px; height: 22px; border-radius: 6px; background: var(--green-soft); color: var(--green);
  font-family: var(--font-num); font-size: 12px; font-weight: 800; display: inline-grid; place-items: center;
}
.pill {
  display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 600;
  padding: 3px 9px; border-radius: 6px; background: var(--bg-2); color: var(--ink-soft);
}
.pill.ok { background: var(--green-soft); color: var(--green); }
.pill.warn { background: rgba(250,157,59,.14); color: var(--orange); }

.env-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
@media (max-width: 680px) { .env-grid { grid-template-columns: 1fr; } }
.env-box { background: var(--bg-2); border-radius: 10px; padding: 11px 14px; border: 1px solid var(--line); }
.env-k { font-size: 12px; color: var(--ink-faint); font-weight: 600; }
.env-v { font-size: 14px; font-weight: 700; color: var(--ink); margin-top: 4px; display: flex; align-items: center; gap: 6px; }
.env-s { font-size: 11.5px; color: var(--ink-soft); margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; flex: 0 0 auto; background: var(--ink-faint); }
.dot.ok { background: var(--green); }
.dot.warn { background: var(--orange); }

details.guide {
  margin-top: 12px; background: var(--bg-2); border-radius: 10px; padding: 9px 14px; border: 1px solid var(--line);
}
details.guide summary { cursor: pointer; font-size: 13px; font-weight: 600; color: var(--blue); user-select: none; }
.guide-body { margin-top: 8px; font-size: 12.5px; color: var(--ink-soft); line-height: 1.7; }
.guide-body code {
  background: var(--card); border: 1px solid var(--line); padding: 1px 6px; border-radius: 5px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: var(--ink);
}

.tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 16px; }
@media (max-width: 640px) { .tabs { grid-template-columns: 1fr; } }
.tab-btn {
  text-align: left; padding: 11px 14px; border-radius: 10px; border: 1.5px solid var(--line);
  background: var(--bg-2); cursor: pointer; transition: all .18s ease;
}
.tab-btn:hover { border-color: var(--green); }
.tab-btn.active { background: var(--green-soft); border-color: var(--green); }
.tab-t { font-size: 14px; font-weight: 700; color: var(--ink); }
.tab-btn.active .tab-t { color: var(--green); }
.tab-s { font-size: 12px; color: var(--ink-soft); margin-top: 2px; }

.pane { display: none; flex-direction: column; gap: 14px; }
.pane.active { display: flex; }

.acc-list { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; }
.acc-card {
  display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 12px;
  border: 1.5px solid var(--line); background: var(--bg-2); cursor: pointer;
  transition: all .18s ease; text-align: left; width: 100%;
}
.acc-card:hover { border-color: var(--green); }
.acc-card.selected { border-color: var(--green); background: var(--green-soft); }
.acc-av {
  width: 44px; height: 44px; border-radius: 9px; overflow: hidden; flex: 0 0 auto;
  background: #dff5e7; border: 1px solid var(--line); display: grid; place-items: center;
  font-weight: 800; color: var(--green); font-size: 18px;
}
.acc-av img { width: 100%; height: 100%; object-fit: cover; display: block; }
.acc-info { min-width: 0; flex: 1; }
.acc-nm { font-size: 15px; font-weight: 700; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.acc-meta { font-size: 12px; color: var(--ink-soft); margin-top: 2px; font-family: var(--font-num); }
.acc-chk {
  width: 22px; height: 22px; border-radius: 50%; border: 1.5px solid var(--line);
  display: grid; place-items: center; flex: 0 0 auto; font-size: 12px; font-weight: 800; color: transparent;
}
.acc-card.selected .acc-chk { background: var(--green); border-color: var(--green); color: #fff; }
.acc-empty {
  padding: 14px; border-radius: 10px; background: var(--bg-2); border: 1px dashed var(--line);
  font-size: 13px; color: var(--ink-soft); line-height: 1.6;
}

.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 600px) { .form-row { grid-template-columns: 1fr; } }
.field { display: flex; flex-direction: column; gap: 6px; }
.field label { font-size: 12.5px; font-weight: 600; color: var(--ink-soft); }
select, input[type="text"], input[type="date"] {
  width: 100%; padding: 9px 12px; border-radius: 8px; border: 1px solid var(--line);
  background: var(--bg-2); color: var(--ink); font-size: 13.5px; font-family: var(--font);
}
select:focus, input:focus { outline: 2px solid var(--green); outline-offset: 1px; }
.check-row { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--ink-soft); cursor: pointer; }
.check-row input { width: 16px; height: 16px; }

.year-pills { display: flex; flex-wrap: wrap; gap: 7px; }
.yr-pill {
  border: 1px solid var(--line); background: var(--bg-2); color: var(--ink-soft);
  padding: 6px 14px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer;
  transition: all .15s ease;
}
.yr-pill:hover { border-color: var(--green); color: var(--green); }
.yr-pill.active { background: var(--green); border-color: var(--green); color: #fff; }

.dropzone {
  border: 2px dashed var(--line); border-radius: 12px; padding: 24px 16px; text-align: center;
  background: var(--bg-2); cursor: pointer; transition: all .18s ease;
}
.dropzone:hover, .dropzone.drag { border-color: var(--green); background: var(--green-soft); }
.dropzone-t { font-size: 14.5px; font-weight: 700; color: var(--ink); }
.dropzone-s { font-size: 12px; color: var(--ink-soft); margin-top: 4px; }
.file-chip {
  display: inline-flex; align-items: center; gap: 6px; margin-top: 10px;
  padding: 4px 10px; border-radius: 6px; background: var(--bubble); color: var(--bubble-ink);
  font-size: 12.5px; font-weight: 600;
}

.export-list { display: flex; flex-direction: column; gap: 8px; }
.export-item {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 10px 12px; border-radius: 10px; background: var(--bg-2); border: 1px solid var(--line);
}
.export-nm { font-size: 13.5px; font-weight: 600; color: var(--ink); word-break: break-all; }
.export-meta { font-size: 11.5px; color: var(--ink-faint); margin-top: 2px; font-family: var(--font-num); }

.progress-card { display: none; }
.progress-card.show { display: block; }
.prog-track { height: 10px; border-radius: 99px; background: var(--bg-2); overflow: hidden; margin: 10px 0 8px; }
.prog-fill {
  height: 100%; width: 0%; background: linear-gradient(90deg, #95ec69, #07c160);
  border-radius: 99px; transition: width .35s ease;
}
.prog-meta { display: flex; justify-content: space-between; font-size: 12.5px; color: var(--ink-soft); }
.err-box {
  margin-top: 10px; padding: 10px 12px; border-radius: 8px;
  background: rgba(250,81,81,.1); color: var(--red); font-size: 13px; line-height: 1.5;
  display: none;
}
.err-box.show { display: block; }

.result-box {
  margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--line);
  display: none; flex-direction: column; gap: 12px;
}
.result-box.show { display: flex; }
.res-kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
@media (max-width: 600px) { .res-kpis { grid-template-columns: repeat(2, 1fr); } }
.res-k { background: var(--bg-2); border-radius: 9px; padding: 10px 12px; }
.res-k .v { font-family: var(--font-num); font-size: 19px; font-weight: 800; color: var(--green); }
.res-k .l { font-size: 11.5px; color: var(--ink-soft); margin-top: 2px; }
.res-actions { display: flex; flex-wrap: wrap; gap: 8px; }
</style>
</head>
<body>
<div class="shell">
  <header class="topbar">
    <div class="brand">
      <div class="brand-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="#fff"><path d="M8.5 4C4.9 4 2 6.5 2 9.6c0 1.8 1 3.4 2.5 4.4l-.6 2.1 2.2-1.1c.8.2 1.6.3 2.4.3.3 0 .6 0 .9-.1-.2-.6-.3-1.2-.3-1.8 0-3 2.8-5.4 6.3-5.4.3 0 .6 0 .9.1C15.6 5.7 12.3 4 8.5 4zm7.4 5.2c-3 0-5.4 2-5.4 4.5s2.4 4.5 5.4 4.5c.7 0 1.3-.1 1.9-.3l1.8.9-.5-1.7c1.3-.8 2.2-2.1 2.2-3.4 0-2.5-2.4-4.5-5.4-4.5z"/></svg>
      </div>
      <div>
        <div class="brand-t">WeMemo · 微信年度报告</div>
        <div class="brand-s">纯本地离线生成，聊天记录不出本机</div>
      </div>
    </div>
    <div class="top-actions">
      <button type="button" class="btn soft" id="demoBtn">预览示例报告</button>
      <button type="button" class="btn" id="refreshEnvBtn">重新检测</button>
      <button type="button" class="btn" id="themeBtn">深色</button>
    </div>
  </header>

  <section class="card">
    <div class="card-h">
      <div class="card-title"><span class="step-num">1</span>本机环境</div>
      <span class="pill" id="envBadge">检测中…</span>
    </div>
    <div class="env-grid">
      <div class="env-box">
        <div class="env-k">Mac 微信</div>
        <div class="env-v" id="envWechat">检测中…</div>
        <div class="env-s" id="envWechatSub">--</div>
      </div>
      <div class="env-box">
        <div class="env-k">同步引擎</div>
        <div class="env-v" id="envChatlog">检测中…</div>
        <div class="env-s" id="envChatlogSub">--</div>
      </div>
      <div class="env-box">
        <div class="env-k">微信账号</div>
        <div class="env-v" id="envAccounts">检测中…</div>
        <div class="env-s" id="envAccountsSub">--</div>
      </div>
    </div>

    <details class="guide" id="macGuide">
      <summary>首次在 Mac 使用？查看 3 步配置</summary>
      <div class="guide-body">
        <p>1. 安装 <code>chatlog</code>（<code>go install github.com/sjzar/chatlog@latest</code>）。</p>
        <p>2. 终端运行 <code>chatlog</code> 完成一次「获取密钥」与「解密数据」（仅需一次）。</p>
        <p>3. 已有导出文件？可直接切换到「导入聊天文件」拖入生成。</p>
      </div>
    </details>
  </section>

  <section class="card">
    <div class="card-h">
      <div class="card-title"><span class="step-num">2</span>选择账号与年份</div>
    </div>

    <div class="tabs" role="tablist">
      <button type="button" class="tab-btn active" data-tab="mac">
        <div class="tab-t">本机微信同步</div>
        <div class="tab-s">读取 Mac 微信记录</div>
      </button>
      <button type="button" class="tab-btn" data-tab="import">
        <div class="tab-t">导入聊天文件</div>
        <div class="tab-s">JSONL / JSON / CSV / 解密目录</div>
      </button>
      <button type="button" class="tab-btn" data-tab="existing">
        <div class="tab-t">历史记录</div>
        <div class="tab-s">用已导出记录快速生成</div>
      </button>
    </div>

    <div class="pane active" id="pane-mac">
      <div class="field">
        <label>微信账号</label>
        <div class="acc-list" id="accList">
          <div class="acc-empty">正在识别本机微信账号…</div>
        </div>
      </div>
      <div class="field">
        <label>统计年份</label>
        <div class="year-pills" id="yearPills"></div>
      </div>
      <div class="form-row" id="macCustomDates" style="display:none;">
        <div class="field"><label for="macStart">开始日期</label><input type="date" id="macStart" value="2026-01-01" /></div>
        <div class="field"><label for="macEnd">结束日期</label><input type="date" id="macEnd" value="2026-12-31" /></div>
      </div>
      <label class="check-row">
        <input type="checkbox" id="macDoDecrypt" checked />
        <span>生成前同步微信最新消息</span>
      </label>
      <div>
        <button type="button" class="btn primary" id="macRunBtn">生成年度报告</button>
      </div>
    </div>

    <div class="pane" id="pane-import">
      <div class="dropzone" id="dropzone">
        <div class="dropzone-t">拖入聊天记录文件，或点击选择</div>
        <div class="dropzone-s">支持 .jsonl / .json / .csv</div>
        <div id="fileChipWrap"></div>
        <input type="file" id="fileInput" accept=".jsonl,.json,.csv,.ndjson" style="display:none;" />
      </div>
      <div class="form-row">
        <div class="field">
          <label for="dirPathInput">或填写已解密目录路径</label>
          <input type="text" id="dirPathInput" placeholder="~/Documents/chatlog/你的账号目录" />
        </div>
        <div class="field">
          <label for="importYear">年份范围</label>
          <select id="importYear">
            <option value="all">全部记录</option>
            <option value="2026">2026 年</option>
            <option value="2025">2025 年</option>
          </select>
        </div>
      </div>
      <div>
        <button type="button" class="btn primary" id="importRunBtn">生成年度报告</button>
      </div>
    </div>

    <div class="pane" id="pane-existing">
      <div class="export-list" id="existingList">
        <div style="font-size:13px;color:var(--ink-soft);">扫描中…</div>
      </div>
    </div>
  </section>

  <section class="card progress-card" id="progressCard">
    <div class="card-h">
      <div class="card-title"><span class="step-num">3</span>生成结果</div>
      <span class="pill" id="jobStatePill">准备中</span>
    </div>
    <div class="prog-track"><div class="prog-fill" id="progFill"></div></div>
    <div class="prog-meta">
      <span id="progStage">等待开始…</span>
      <span id="progPct" style="font-family:var(--font-num);font-weight:700;">0%</span>
    </div>
    <div class="err-box" id="errBox"></div>

    <div class="result-box" id="resultBox">
      <div class="res-kpis" id="resKpis"></div>
      <div class="res-actions">
        <a class="btn primary" id="openReportLink" href="#" target="_blank" rel="noopener">打开年度报告 ↗</a>
        <a class="btn" id="downloadReportLink" href="#">下载离线 HTML</a>
        <button type="button" class="btn" id="saveDesktopBtn">保存到桌面</button>
      </div>
      <div id="saveDesktopMsg" style="font-size:12px;color:var(--green);display:none;"></div>
    </div>
  </section>
</div>

<script>
let envData = null;
let selectedAccountId = '';
let selectedYear = '2026';
let selectedFile = null;
let activeJobId = null;
let pollTimer = null;

const $ = (id) => document.getElementById(id);

// Modern two-state color-scheme toggle respecting OS preference
(function initTheme() {
  const btn = $('themeBtn');
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (!btn || !meta) return;
  const mq = window.matchMedia('(prefers-color-scheme: dark)');
  const getStored = () => { try { return localStorage.getItem('wememo-color-scheme'); } catch (e) { return null; } };
  const isDark = () => { const s = getStored(); return s ? s === 'dark' : mq.matches; };
  const sync = () => { btn.textContent = isDark() ? '浅色' : '深色'; };
  sync();
  mq.addEventListener('change', sync);
  window.addEventListener('storage', (e) => {
    if (e.key === 'wememo-color-scheme') { meta.content = e.newValue || 'light dark'; sync(); }
  });
  btn.addEventListener('click', () => {
    const target = isDark() ? 'light' : 'dark';
    const sys = mq.matches ? 'dark' : 'light';
    try {
      if (target === sys) localStorage.removeItem('wememo-color-scheme');
      else localStorage.setItem('wememo-color-scheme', target);
    } catch (e) {}
    meta.content = (target === sys) ? 'light dark' : target;
    sync();
  });
})();

document.querySelectorAll('.tab-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    const t = btn.dataset.tab;
    document.querySelectorAll('.tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.pane').forEach((p) => p.classList.toggle('active', p.id === 'pane-' + t));
  });
});

const dz = $('dropzone');
const fi = $('fileInput');
dz.addEventListener('click', () => fi.click());
dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('drag'); });
dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
dz.addEventListener('drop', (e) => {
  e.preventDefault();
  dz.classList.remove('drag');
  if (e.dataTransfer.files && e.dataTransfer.files[0]) pickFile(e.dataTransfer.files[0]);
});
fi.addEventListener('change', () => { if (fi.files && fi.files[0]) pickFile(fi.files[0]); });

function pickFile(f) {
  selectedFile = f;
  const mb = (f.size / (1024 * 1024)).toFixed(2);
  $('fileChipWrap').innerHTML = `<span class="file-chip">${escH(f.name)} · ${mb} MB</span>`;
}

function escH(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function renderYearPills(years) {
  const list = (years && years.length) ? years.map(String) : ['2026', '2025'];
  if (!list.includes(selectedYear) && selectedYear !== 'all' && selectedYear !== 'custom') {
    selectedYear = list[0];
  }
  const pills = list.map(y => ({ v: y, t: y + ' 年' }))
    .concat([{ v: 'all', t: '全部' }, { v: 'custom', t: '自定义' }]);
  $('yearPills').innerHTML = pills.map(p =>
    `<button type="button" class="yr-pill${p.v === selectedYear ? ' active' : ''}" data-yr="${escH(p.v)}">${escH(p.t)}</button>`
  ).join('');
  document.querySelectorAll('[data-yr]').forEach((b) => {
    b.addEventListener('click', () => {
      selectedYear = b.dataset.yr;
      document.querySelectorAll('[data-yr]').forEach(x => x.classList.toggle('active', x === b));
      $('macCustomDates').style.display = selectedYear === 'custom' ? 'grid' : 'none';
    });
  });
  $('macCustomDates').style.display = selectedYear === 'custom' ? 'grid' : 'none';
}

function renderAccountCards(accs) {
  const wrap = $('accList');
  if (!accs.length) {
    selectedAccountId = '';
    wrap.innerHTML = '<div class="acc-empty">未检测到已同步的微信账号，请查看上方 3 步配置或使用「导入聊天文件」。</div>';
    renderYearPills([]);
    return;
  }
  if (!accs.some(a => a.account === selectedAccountId)) {
    const def = accs.find(a => a.is_default) || accs[0];
    selectedAccountId = def.account;
  }
  wrap.innerHTML = accs.map((a) => {
    const sel = a.account === selectedAccountId;
    const av = a.avatar && String(a.avatar).startsWith('data:image/')
      ? `<img src="${escH(a.avatar)}" alt="${escH(a.display_name)}" />`
      : escH((a.display_name || '微')[0]);
    const yrTxt = a.years && a.years.length
      ? (a.years.length > 1 ? `${a.years[a.years.length - 1]}–${a.years[0]} 年` : `${a.years[0]} 年`)
      : '待同步';
    const meta = `微信 ${a.full_version || a.version || ''} · ${a.wxid_masked || ''} · ${yrTxt}`;
    return `
      <button type="button" class="acc-card${sel ? ' selected' : ''}" data-acc="${escH(a.account)}">
        <span class="acc-av">${av}</span>
        <span class="acc-info">
          <div class="acc-nm">${escH(a.display_name || '本机微信账号')}</div>
          <div class="acc-meta">${escH(meta)}</div>
        </span>
        <span class="acc-chk" aria-hidden="true">✓</span>
      </button>`;
  }).join('');

  document.querySelectorAll('[data-acc]').forEach((card) => {
    card.addEventListener('click', () => {
      selectedAccountId = card.dataset.acc;
      renderAccountCards(accs);
    });
  });

  const cur = accs.find(a => a.account === selectedAccountId) || accs[0];
  renderYearPills(cur.years || []);
  $('macDoDecrypt').checked = !cur.has_decrypted_db && cur.has_key;
}

async function loadEnv() {
  $('envBadge').textContent = '检测中…';
  $('envBadge').className = 'pill';
  try {
    const r = await fetch('/api/detect');
    envData = await r.json();
    const wx = envData.wechat || {};
    $('envWechat').innerHTML = `<span class="dot ${wx.installed ? 'ok' : 'warn'}"></span><span>${wx.installed ? '已安装' : '未安装'}</span>`;
    $('envWechatSub').textContent = wx.installed
      ? `v${wx.version || '?'} · ${wx.running ? '运行中' : '未启动'}`
      : '未找到 WeChat.app';

    $('envChatlog').innerHTML = `<span class="dot ${envData.chatlog_installed ? 'ok' : 'warn'}"></span><span>${envData.chatlog_installed ? '已就绪' : '未安装'}</span>`;
    $('envChatlogSub').textContent = envData.chatlog_installed ? 'chatlog 可用' : '可使用文件导入';

    const accs = envData.accounts || [];
    const defAcc = accs.find(a => a.is_default) || accs[0];
    $('envAccounts').innerHTML = `<span class="dot ${accs.length ? 'ok' : 'warn'}"></span><span>${defAcc ? escH(defAcc.display_name) : '未发现'}</span>`;
    $('envAccountsSub').textContent = accs.length > 1
      ? `共 ${accs.length} 个账号`
      : (defAcc ? `${defAcc.wxid_masked || ''}` : '待配置');

    const ready = accs.some(a => a.has_decrypted_db || (a.has_key && envData.chatlog_installed));
    $('envBadge').textContent = ready ? '已就绪' : '待配置';
    $('envBadge').className = 'pill ' + (ready ? 'ok' : 'warn');
    if (!ready) $('macGuide').open = true;

    renderAccountCards(accs);

    const ex = envData.existing_exports || [];
    if (ex.length) {
      $('existingList').innerHTML = ex.map((it) => `
        <div class="export-item">
          <div>
            <div class="export-nm">${escH(it.name)}</div>
            <div class="export-meta">${it.size_mb} MB · ${escH(it.mtime)}</div>
          </div>
          <button type="button" class="btn soft" data-use-path="${escH(it.path)}">生成报告</button>
        </div>`).join('');
      document.querySelectorAll('[data-use-path]').forEach((b) => {
        b.addEventListener('click', () => startJob('/api/use-existing', { jsonl_path: b.dataset.usePath }));
      });
    } else {
      $('existingList').innerHTML = '<div style="font-size:13px;color:var(--ink-soft);">暂无历史记录。</div>';
    }
  } catch (e) {
    $('envBadge').textContent = '检测失败';
    $('envBadge').className = 'pill warn';
  }
}

$('refreshEnvBtn').addEventListener('click', loadEnv);

function showProgress() {
  $('progressCard').classList.add('show');
  $('errBox').classList.remove('show');
  $('resultBox').classList.remove('show');
  $('saveDesktopMsg').style.display = 'none';
  $('jobStatePill').textContent = '处理中';
  $('jobStatePill').className = 'pill';
  $('progFill').style.width = '5%';
  $('progPct').textContent = '5%';
  $('progStage').textContent = '启动中…';
  $('progressCard').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function setBusy(busy) {
  ['macRunBtn', 'importRunBtn', 'demoBtn'].forEach(id => { if ($(id)) $(id).disabled = busy; });
}

async function startJob(url, bodyObj) {
  showProgress();
  setBusy(true);
  try {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bodyObj || {}),
    });
    const data = await r.json();
    if (!r.ok || !data.job_id) throw new Error(data.error || '启动失败');
    activeJobId = data.job_id;
    pollJob();
  } catch (e) {
    showError(e.message || String(e));
    setBusy(false);
  }
}

async function pollJob() {
  if (!activeJobId) return;
  clearTimeout(pollTimer);
  try {
    const r = await fetch('/api/job/' + encodeURIComponent(activeJobId));
    const job = await r.json();
    const pct = Math.max(0, Math.min(100, job.pct || 0));
    $('progFill').style.width = pct + '%';
    $('progPct').textContent = pct + '%';
    $('progStage').textContent = job.stage || '处理中…';

    if (job.status === 'done') {
      setBusy(false);
      $('jobStatePill').textContent = '已完成';
      $('jobStatePill').className = 'pill ok';
      renderResult(job.result);
      loadEnv();
      return;
    }
    if (job.status === 'error') {
      setBusy(false);
      showError(job.error || '生成失败');
      return;
    }
    pollTimer = setTimeout(pollJob, 450);
  } catch (e) {
    setBusy(false);
    showError('本地服务连接已断开，请重新启动。');
  }
}

function showError(msg) {
  $('jobStatePill').textContent = '失败';
  $('jobStatePill').className = 'pill warn';
  $('errBox').textContent = msg;
  $('errBox').classList.add('show');
}

function renderResult(res) {
  const kpis = [
    { v: (res.total_messages || 0).toLocaleString(), l: '对话消息' },
    { v: (res.active_days || 0) + ' 天', l: '活跃天数' },
    { v: (res.active_chats || 0) + ' 个', l: '聊天窗口' },
    { v: (res.new_friends || 0) + ' 位', l: '新朋友' },
  ];
  $('resKpis').innerHTML = kpis.map(k => `<div class="res-k"><div class="v">${escH(k.v)}</div><div class="l">${escH(k.l)}</div></div>`).join('');
  $('openReportLink').href = '/api/report/' + encodeURIComponent(res.report_id);
  $('downloadReportLink').href = '/api/download/' + encodeURIComponent(res.report_id);
  $('saveDesktopBtn').onclick = async () => {
    const r = await fetch('/api/save-desktop/' + encodeURIComponent(res.report_id), { method: 'POST' });
    const d = await r.json();
    const msgEl = $('saveDesktopMsg');
    msgEl.style.display = 'block';
    msgEl.style.color = r.ok ? 'var(--green)' : 'var(--red)';
    msgEl.textContent = r.ok ? `已保存：${d.path}` : (d.error || '保存失败');
  };
  $('resultBox').classList.add('show');
}

$('macRunBtn').addEventListener('click', () => {
  if (!selectedAccountId) {
    showProgress();
    showError('未检测到微信账号，请先完成配置或导入聊天文件。');
    return;
  }
  startJob('/api/sync-and-generate', {
    account: selectedAccountId,
    year: selectedYear === 'custom' ? 'all' : selectedYear,
    start_date: selectedYear === 'custom' ? $('macStart').value : null,
    end_date: selectedYear === 'custom' ? $('macEnd').value : null,
    decrypt: $('macDoDecrypt').checked,
  });
});

$('importRunBtn').addEventListener('click', async () => {
  const dirPath = $('dirPathInput').value.trim();
  const yr = $('importYear').value;
  if (dirPath && !selectedFile) {
    startJob('/api/import-dir', { work_dir: dirPath, year: yr });
    return;
  }
  if (!selectedFile) {
    showProgress();
    showError('请先选择聊天记录文件，或填写已解密目录路径。');
    return;
  }
  showProgress();
  setBusy(true);
  $('progStage').textContent = `导入 ${selectedFile.name}…`;
  try {
    const r = await fetch('/api/upload-and-generate?filename=' + encodeURIComponent(selectedFile.name) + '&year=' + encodeURIComponent(yr), {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream' },
      body: selectedFile,
    });
    const data = await r.json();
    if (!r.ok || !data.job_id) throw new Error(data.error || '导入失败');
    activeJobId = data.job_id;
    pollJob();
  } catch (e) {
    showError(e.message || String(e));
    setBusy(false);
  }
});

$('demoBtn').addEventListener('click', () => startJob('/api/demo', {}));

loadEnv();
</script>
</body>
</html>
"""
