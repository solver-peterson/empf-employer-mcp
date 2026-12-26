"""Offline & local-loopback unit tests for Zero-PII Streamable HTTP Remote MCP."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from empf_employer.remote_http import (
    MAX_HTTP_BODY_BYTES,
    REMOTE_SERVER_NAME,
    REMOTE_ZERO_PII_TOOL_NAMES,
    create_http_server,
    handle_http_mcp,
)

ROOT = Path(__file__).resolve().parents[1]


class TestRemoteHTTPMCP(unittest.TestCase):
    def test_get_health_options_and_delete(self) -> None:
        st_opt, hdr_opt, body_opt = handle_http_mcp("OPTIONS")
        self.assertEqual(st_opt, 204)
        self.assertEqual(hdr_opt["Access-Control-Allow-Origin"], "*")
        self.assertEqual(body_opt, b"")

        st_del, _, _ = handle_http_mcp("DELETE")
        self.assertEqual(st_del, 204)

        st_get, _, body_get = handle_http_mcp("GET")
        self.assertEqual(st_get, 200)
        data = json.loads(body_get.decode("utf-8"))
        self.assertTrue(data["ok"])
        self.assertEqual(data["name"], REMOTE_SERVER_NAME)
        self.assertEqual(data["tools_count"], 7)
        self.assertEqual(set(data["tools"]), REMOTE_ZERO_PII_TOOL_NAMES)
        self.assertIn("get_portal_entry_guide", REMOTE_ZERO_PII_TOOL_NAMES)

    def test_remote_lists_only_zero_pii_tools_and_blocks_local_csv_tools(self) -> None:
        list_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode("utf-8")
        st, _, body = handle_http_mcp("POST", list_req)
        self.assertEqual(st, 200)
        names = {t["name"] for t in json.loads(body.decode("utf-8"))["result"]["tools"]}
        self.assertEqual(names, REMOTE_ZERO_PII_TOOL_NAMES)
        self.assertNotIn("validate_payroll_csv", names)
        self.assertNotIn("export_mapped_template_csv", names)

        # Calling a local CSV tool remotely MUST be rejected for PDPO privacy
        for blocked in ("validate_payroll_csv", "export_normalized_payroll_csv", "export_mapped_template_csv"):
            req = json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": blocked, "arguments": {"input_path": "/etc/passwd"}},
                }
            ).encode("utf-8")
            st_b, _, body_b = handle_http_mcp("POST", req)
            self.assertEqual(st_b, 200)
            resp = json.loads(body_b.decode("utf-8"))
            self.assertEqual(resp["error"]["code"], -32602)
            self.assertIn("local-only", resp["error"]["message"])

    def test_notification_batch_and_oversized_payload(self) -> None:
        # Notification -> 202 Accepted with empty body
        notif = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}).encode("utf-8")
        st_n, _, body_n = handle_http_mcp("POST", notif)
        self.assertEqual(st_n, 202)
        self.assertEqual(body_n, b"")

        # Oversized payload (> 64KB) -> 413
        huge = b" " * (MAX_HTTP_BODY_BYTES + 10)
        st_h, _, _ = handle_http_mcp("POST", huge)
        self.assertEqual(st_h, 413)

        # Batch request
        batch = json.dumps(
            [
                {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "calculate_mpf",
                        "arguments": {"relevant_income_hkd": "400000", "regime": "self_employed_yearly"},
                    },
                },
            ]
        ).encode("utf-8")
        st_batch, _, body_batch = handle_http_mcp("POST", batch)
        self.assertEqual(st_batch, 200)
        arr = json.loads(body_batch.decode("utf-8"))
        self.assertEqual(len(arr), 2)
        calc_data = json.loads(arr[1]["result"]["content"][0]["text"])
        self.assertEqual(calc_data["employee_mandatory_hkd"], "18000.00")

    def test_live_loopback_http_server_and_vercel_entrypoint(self) -> None:
        # Verify Vercel api/mcp.py exports handler cleanly
        import importlib.util

        spec = importlib.util.spec_from_file_location("vercel_api_mcp", str(ROOT / "api" / "mcp.py"))
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)
        self.assertTrue(hasattr(mod, "handler"))

        server = create_http_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            url = f"{base}/mcp/employer"
            with urllib.request.urlopen(url, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                health = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(health["ok"])
                self.assertEqual(health["version"], "0.7.0")
                self.assertEqual(health["tools_count"], 7)
                self.assertIn("/mcp/employer", health["endpoints"])

            # Default headless mode returns JSON health at "/" as well
            with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("application/json", resp.headers.get("Content-Type", ""))
                root_health = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(root_health["version"], "0.7.0")
                self.assertEqual(root_health["tools_count"], 7)

            # Unreleased /mcp/personal and unknown routes MUST return 404
            for bad_path in ("/mcp/personal", "/mcp/personal/health", "/assets/styles.css"):
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}{bad_path}", timeout=5)
                self.assertEqual(ctx.exception.code, 404)

            req_body = json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "tools/call",
                    "params": {"name": "search_employer_knowledge", "arguments": {"query": "董事袍金"}},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=req_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                kb = json.loads(payload["result"]["content"][0]["text"])
                self.assertEqual(kb["matches"][0]["guide_id"], "directors-and-self-employed")
                self.assertEqual(payload["result"]["structuredContent"], kb)

            # Live get_portal_entry_guide over HTTP (60-day grace + voluntary + 5% surcharge)
            pg_body = json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 100,
                    "method": "tools/call",
                    "params": {
                        "name": "get_portal_entry_guide",
                        "arguments": {
                            "scenario": "monthly_contribution",
                            "relevant_income_hkd": "20000",
                            "start_date": "2026-01-16",
                            "period": "2026-02",
                            "er_voluntary_rate_pct": "5",
                            "ee_voluntary_hkd": "500",
                            "payment_date": "2026-04-15",
                        },
                    },
                }
            ).encode("utf-8")
            pg_req = urllib.request.Request(
                url,
                data=pg_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(pg_req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                pg_payload = json.loads(resp.read().decode("utf-8"))
                pg_data = pg_payload["result"]["structuredContent"]
                calc = pg_data["calculation"]
                self.assertEqual(calc["employer_mandatory_hkd"], "1000.00")
                self.assertTrue(calc["is_first_contribution_grace"])
                self.assertEqual(calc["contribution_due_date"], "2026-04-10")
                self.assertEqual(calc["employer_voluntary_hkd"], "1000.00")
                self.assertEqual(calc["employee_voluntary_hkd"], "500.00")
                self.assertTrue(calc["late_payment"]["is_late"])
                self.assertEqual(calc["late_payment"]["surcharge_hkd"], "50.00")
                eemc = {e["field_key"]: e for e in pg_data["field_entries"]}["eemc"]
                self.assertTrue(eemc["leave_blank"])
                self.assertEqual(eemc["copy_value"], "")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_optional_empf_web_dir_serving_and_path_traversal_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            web_root = Path(tmpdir) / "web"
            (web_root / "assets").mkdir(parents=True)
            (web_root / "index.html").write_text("<html><body>hello static</body></html>", encoding="utf-8")
            (web_root / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")
            (Path(tmpdir) / "secret.txt").write_text("top-secret", encoding="utf-8")

            with mock.patch.dict(os.environ, {"EMPF_WEB_DIR": str(web_root)}):
                server = create_http_server(host="127.0.0.1", port=0)
                port = server.server_address[1]
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    base = f"http://127.0.0.1:{port}"
                    with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        self.assertIn("text/html", resp.headers.get("Content-Type", ""))
                        self.assertIn("hello static", resp.read().decode("utf-8"))

                    with urllib.request.urlopen(f"{base}/assets/app.js", timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        self.assertIn("javascript", resp.headers.get("Content-Type", ""))

                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(f"{base}/assets/../../secret.txt", timeout=5)
                    self.assertEqual(ctx.exception.code, 404)
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
