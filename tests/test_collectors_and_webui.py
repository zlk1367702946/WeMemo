import importlib.util
import json
import pathlib
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_mod(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class CollectorsAndWebUITests(unittest.TestCase):
    def test_universal_importer_handles_csv_and_year_filter(self):
        imp = load_mod("universal_importer", "scripts/collectors/universal_importer.py")
        csv_text = (
            "StrTalker,NickName,IsSender,StrTime,Type,StrContent\n"
            "wxid_alice,Alice,1,2026-03-10 10:00:00,1,今天天气不错\n"
            "wxid_alice,Alice,0,2026-03-10 10:01:00,1,哈哈哈确实\n"
            "wxid_bob,Bob,1,2025-11-01 09:00:00,1,去年的消息\n"
        )
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "export.csv"
            src.write_text(csv_text, encoding="utf-8")
            out_dir = pathlib.Path(td) / "out"
            res = imp.import_chat_file(str(src), str(out_dir), year="2026")
            self.assertEqual(res["message_count"], 2)
            self.assertEqual(res["start_date"], "2026-03-10")
            rows = [json.loads(line) for line in pathlib.Path(res["jsonl_path"]).read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["chat_name"], "Alice")
            self.assertTrue(rows[0]["is_self"])
            self.assertFalse(rows[1]["is_self"])

    def test_mac_detect_never_exposes_data_key(self):
        col = load_mod("mac_chatlog", "scripts/collectors/mac_chatlog.py")
        with tempfile.TemporaryDirectory() as td:
            cfg = pathlib.Path(td) / "chatlog.json"
            cfg.write_text(json.dumps({
                "last_account": "demo_acc",
                "history": [{
                    "account": "demo_acc",
                    "platform": "darwin",
                    "version": 3,
                    "full_version": "3.8.10",
                    "data_dir": td,
                    "work_dir": td,
                    "data_key": "SUPER_SECRET_HEX_KEY_DO_NOT_LEAK",
                }],
            }), encoding="utf-8")
            env = col.detect_environment(chatlog_config_path=str(cfg))
            dumped = json.dumps(env, ensure_ascii=False)
            self.assertNotIn("SUPER_SECRET_HEX_KEY_DO_NOT_LEAK", dumped)
            self.assertEqual(len(env["accounts"]), 1)
            self.assertTrue(env["accounts"][0]["has_key"])

    def test_webui_loopback_endpoints_and_demo_pipeline(self):
        srv = load_mod("webui_server", "scripts/webui/server.py")
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.WizardHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            # 1. Index returns WeUI wizard HTML
            with urllib.request.urlopen(base + "/", timeout=5) as r:
                body = r.read().decode("utf-8")
                self.assertEqual(r.status, 200)
                self.assertIn("WeMemo · 微信年度报告", body)
                self.assertIn("预览示例报告", body)

            # 2. Reject non-localhost Host header (DNS rebinding guard)
            bad_req = urllib.request.Request(base + "/api/detect", headers={"Host": "evil.example.com"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(bad_req, timeout=5)
            self.assertEqual(ctx.exception.code, 403)

            # 3. Trigger /api/demo end-to-end and verify generated report HTML
            req = urllib.request.Request(
                base + "/api/demo",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                job_id = json.loads(r.read().decode("utf-8"))["job_id"]

            job = None
            for _ in range(80):
                with urllib.request.urlopen(f"{base}/api/job/{job_id}", timeout=5) as r:
                    job = json.loads(r.read().decode("utf-8"))
                if job["status"] in ("done", "error"):
                    break
                time.sleep(0.1)

            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "done", msg=f"Demo job failed: {job}")
            rid = job["result"]["report_id"]
            with urllib.request.urlopen(f"{base}/api/report/{rid}", timeout=5) as r:
                report_html = r.read().decode("utf-8")
            self.assertIn('id="posterData"', report_html)
            self.assertIn('data-export-poster="1"', report_html)
            self.assertIn('<dialog class="wx-dialog"', report_html)
            self.assertNotIn("wx.qlogo.cn", report_html)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
