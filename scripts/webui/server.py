#!/usr/bin/env python3
"""Pure-local loopback HTTP server powering the WeChat Annual Report WeUI Wizard.

Security & privacy properties:
- Binds strictly to 127.0.0.1 (never listens on LAN/0.0.0.0).
- Rejects non-localhost Host headers (DNS-rebinding defense).
- Serves only generated report IDs registered in memory (no arbitrary file reads).
- Zero external network requests.
"""

import argparse
import importlib.util
import json
import os
import pathlib
import shutil
import socket
import sys
import tempfile
import threading
import urllib.parse
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = os.path.expanduser("~/.wechat-insight/data")
DEFAULT_REPORT_DIR = os.path.expanduser("~/.wechat-insight/reports")
DEFAULT_UPLOAD_DIR = os.path.expanduser("~/.wechat-insight/uploads")
SAMPLE_JSONL = ROOT / "docs" / "sample" / "messages_sample.jsonl"


def _load_module(name, rel_path):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


MAC_COLLECTOR = _load_module("mac_chatlog", "scripts/collectors/mac_chatlog.py")
IMPORTER = _load_module("universal_importer", "scripts/collectors/universal_importer.py")
REPORT_DATA = _load_module("report_data", "scripts/analyze/report_data.py")
SLIDES_REPORT = _load_module("slides_report", "scripts/analyze/slides_report.py")


class WizardState:
    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = {}
        self.reports = {}

    def create_job(self):
        job_id = uuid.uuid4().hex[:12]
        with self.lock:
            self.jobs[job_id] = {
                "id": job_id,
                "status": "running",
                "pct": 5,
                "stage": "正在启动本地任务…",
                "result": None,
                "error": None,
            }
        return job_id

    def update_job(self, job_id, pct=None, stage=None, status=None, result=None, error=None):
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            if pct is not None:
                job["pct"] = pct
            if stage is not None:
                job["stage"] = stage
            if status is not None:
                job["status"] = status
            if result is not None:
                job["result"] = result
            if error is not None:
                job["error"] = error

    def get_job(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            return dict(job) if job else None

    def register_report(self, html_path, filename):
        rid = uuid.uuid4().hex[:12]
        with self.lock:
            self.reports[rid] = {"path": html_path, "filename": filename}
        return rid

    def get_report(self, rid):
        with self.lock:
            item = self.reports.get(rid)
            return dict(item) if item else None


STATE = WizardState()


def _generate_report_from_jsonl(job_id, jsonl_path, out_report_dir=DEFAULT_REPORT_DIR, is_demo=False):
    os.makedirs(out_report_dir, exist_ok=True)
    STATE.update_job(job_id, pct=70, stage="正在分析 18 维聊天指标、情绪与关系轨迹…")

    base_stem = os.path.splitext(os.path.basename(jsonl_path))[0].replace("messages_", "")
    payload_out = os.path.join(out_report_dir, f"report_payload_{base_stem}.json")
    html_out = os.path.join(out_report_dir, f"dashboard_{base_stem}.html")

    payload = REPORT_DATA.build_report_data_payload(
        input_path=jsonl_path,
        output_file=payload_out,
    )
    STATE.update_job(job_id, pct=90, stage="正在渲染 18 页微信 WeUI 年度报告…")
    html_str = SLIDES_REPORT.build_slides_html(payload)
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(html_str)

    ov = payload.get("overview") or {}
    ann = (payload.get("sections") or {}).get("annual") or {}
    year = ann.get("year") or "2026"
    dl_name = f"WeMemo_微信年度报告_{'示例' if is_demo else year}.html"
    rid = STATE.register_report(html_out, dl_name)

    return {
        "report_id": rid,
        "html_path": html_out,
        "filename": dl_name,
        "total_messages": ov.get("total_messages", 0) or 0,
        "active_days": ann.get("active_days") or ov.get("date_span_days") or 0,
        "active_chats": ov.get("active_chat_count", 0) or 0,
        "new_friends": ann.get("new_friends_count", 0) or 0,
    }


def _spawn_job(fn):
    job_id = STATE.create_job()

    def worker():
        try:
            res = fn(job_id)
            STATE.update_job(job_id, pct=100, stage="年度报告已生成！", status="done", result=res)
        except Exception as exc:
            STATE.update_job(job_id, status="error", error=str(exc))

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return job_id


def _is_local_host(host_header: str) -> bool:
    if not host_header:
        return True
    host_only = host_header.split(":", 1)[0].strip().lower()
    return host_only in ("127.0.0.1", "localhost", "[::1]")


class WizardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send_json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, code, html_str, download_name=None):
        raw = html_str.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if download_name:
            encoded = urllib.parse.quote(download_name)
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{encoded}")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 2 * 1024 * 1024))
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _guard_host(self):
        if not _is_local_host(self.headers.get("Host", "")):
            self._send_json(403, {"error": "仅允许本机 localhost 访问"})
            return False
        return True

    def do_GET(self):
        if not self._guard_host():
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            fresh_wizard = _load_module("wizard_html", "scripts/webui/wizard_html.py")
            self._send_html(200, fresh_wizard.WIZARD_HTML)
            return

        if path == "/api/detect":
            fresh_mac = _load_module("mac_chatlog", "scripts/collectors/mac_chatlog.py")
            self._send_json(200, fresh_mac.detect_environment())
            return

        if path.startswith("/api/job/"):
            jid = path.split("/api/job/", 1)[1].strip("/")
            job = STATE.get_job(jid)
            if not job:
                self._send_json(404, {"error": "未找到任务"})
                return
            self._send_json(200, job)
            return

        if path.startswith("/api/report/") or path.startswith("/api/download/"):
            is_dl = path.startswith("/api/download/")
            rid = path.split("/api/download/" if is_dl else "/api/report/", 1)[1].strip("/")
            info = STATE.get_report(rid)
            if not info or not os.path.isfile(info["path"]):
                self._send_json(404, {"error": "报告不存在或已失效"})
                return
            with open(info["path"], encoding="utf-8") as f:
                content = f.read()
            self._send_html(200, content, download_name=info["filename"] if is_dl else None)
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        if not self._guard_host():
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/sync-and-generate":
            body = self._read_json_body()
            account = body.get("account")
            year = body.get("year")
            start_date = body.get("start_date")
            end_date = body.get("end_date")
            do_decrypt = bool(body.get("decrypt", True))

            def run(jid):
                def on_prog(pct, stage):
                    STATE.update_job(jid, pct=pct, stage=stage)

                exp = MAC_COLLECTOR.sync_and_export_mac(
                    account=account,
                    year=year,
                    start_date=start_date,
                    end_date=end_date,
                    decrypt=do_decrypt,
                    out_dir=DEFAULT_DATA_DIR,
                    on_progress=on_prog,
                )
                return _generate_report_from_jsonl(jid, exp["jsonl_path"])

            self._send_json(200, {"job_id": _spawn_job(run)})
            return

        if path == "/api/import-dir":
            body = self._read_json_body()
            work_dir = str(body.get("work_dir") or "").strip()
            year = body.get("year")

            def run(jid):
                def on_prog(pct, stage):
                    STATE.update_job(jid, pct=pct, stage=stage)

                exp = MAC_COLLECTOR.export_decrypted_dir(
                    work_dir=work_dir,
                    out_dir=DEFAULT_DATA_DIR,
                    year=year,
                    on_progress=on_prog,
                )
                return _generate_report_from_jsonl(jid, exp["jsonl_path"])

            self._send_json(200, {"job_id": _spawn_job(run)})
            return

        if path == "/api/upload-and-generate":
            qs = urllib.parse.parse_qs(parsed.query)
            raw_name = (qs.get("filename") or ["upload.jsonl"])[0]
            year = (qs.get("year") or ["all"])[0]
            safe_name = os.path.basename(raw_name) or "upload.jsonl"
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 512 * 1024 * 1024:
                self._send_json(400, {"error": "文件为空或超过 512 MB 限制"})
                return
            os.makedirs(DEFAULT_UPLOAD_DIR, exist_ok=True)
            tmp_path = os.path.join(DEFAULT_UPLOAD_DIR, f"{uuid.uuid4().hex[:8]}_{safe_name}")
            remaining = length
            with open(tmp_path, "wb") as f:
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)

            def run(jid):
                def on_prog(pct, stage):
                    STATE.update_job(jid, pct=pct, stage=stage)

                try:
                    imp = IMPORTER.import_chat_file(
                        input_path=tmp_path,
                        out_dir=DEFAULT_DATA_DIR,
                        year=year,
                        on_progress=on_prog,
                    )
                    return _generate_report_from_jsonl(jid, imp["jsonl_path"])
                finally:
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

            self._send_json(200, {"job_id": _spawn_job(run)})
            return

        if path == "/api/use-existing":
            body = self._read_json_body()
            jsonl_path = os.path.expanduser(str(body.get("jsonl_path") or "").strip())
            # Restrict to DEFAULT_DATA_DIR for safety
            abs_p = os.path.abspath(jsonl_path)
            abs_base = os.path.abspath(DEFAULT_DATA_DIR)
            if not abs_p.startswith(abs_base + os.sep) or not os.path.isfile(abs_p):
                self._send_json(400, {"error": "无效的本地导出文件路径"})
                return

            def run(jid):
                STATE.update_job(jid, pct=35, stage="已加载本地聊天记录，准备生成报告…")
                return _generate_report_from_jsonl(jid, abs_p)

            self._send_json(200, {"job_id": _spawn_job(run)})
            return

        if path == "/api/demo":
            def run(jid):
                if not SAMPLE_JSONL.is_file():
                    raise FileNotFoundError("未找到示例数据文件 docs/sample/messages_sample.jsonl")
                demo_dir = tempfile.mkdtemp(prefix="wechat_insight_demo_")
                STATE.update_job(jid, pct=35, stage="正在加载脱敏示例聊天记录…")
                return _generate_report_from_jsonl(jid, str(SAMPLE_JSONL), out_report_dir=demo_dir, is_demo=True)

            self._send_json(200, {"job_id": _spawn_job(run)})
            return

        if path.startswith("/api/save-desktop/"):
            rid = path.split("/api/save-desktop/", 1)[1].strip("/")
            info = STATE.get_report(rid)
            if not info or not os.path.isfile(info["path"]):
                self._send_json(404, {"error": "报告不存在"})
                return
            desktop = os.path.expanduser("~/Desktop")
            os.makedirs(desktop, exist_ok=True)
            dst = os.path.join(desktop, info["filename"])
            shutil.copy2(info["path"], dst)
            self._send_json(200, {"path": dst})
            return

        self._send_json(404, {"error": "Not found"})


def _pick_free_port(preferred=8765):
    for port in range(preferred, preferred + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def serve(port=8765, open_browser=True):
    actual_port = _pick_free_port(port)
    httpd = ThreadingHTTPServer(("127.0.0.1", actual_port), WizardHandler)
    bound_port = httpd.server_address[1]
    url = f"http://127.0.0.1:{bound_port}/"
    print("=" * 52)
    print("WeMemo · 微信年度报告（本地向导）已启动")
    print(f"访问地址: {url}")
    print("仅监听本机 127.0.0.1 · 按 Ctrl+C 停止")
    print("=" * 52)
    sys.stdout.flush()

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已安全关闭本地向导服务。")
    finally:
        httpd.server_close()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="启动微信年度聊天报告本地 WeUI 向导")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765，占用时自动顺延）")
    parser.add_argument("--no-open", action="store_true", help="启动后不自动打开浏览器")
    args = parser.parse_args(argv)
    return serve(port=args.port, open_browser=not args.no_open)


if __name__ == "__main__":
    import sys
    raise SystemExit(main())
