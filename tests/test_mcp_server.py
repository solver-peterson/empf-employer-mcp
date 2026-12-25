"""Offline unit tests for scripts/mcp_server.py (JSON-RPC 2.0 over stdio)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from mcp_server import handle_request  # noqa: E402


class TestMCPServer(unittest.TestCase):
    def test_initialize_and_list_tools(self) -> None:
        init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "empf-employer-payroll-mcp")

        notif = handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertIsNone(notif)

        listed = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in listed["result"]["tools"]]
        self.assertEqual(names, ["calculate_mpf", "validate_payroll_csv", "export_normalized_payroll_csv"])

    def test_calculate_mpf_tool(self) -> None:
        resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "calculate_mpf",
                    "arguments": {"relevant_income_hkd": "45000", "is_new_hire": True},
                },
            }
        )
        self.assertFalse(resp["result"]["isError"])
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(data["employer_mandatory_hkd"], "1500.00")
        self.assertEqual(data["employee_mandatory_hkd"], "1500.00")
        self.assertEqual(data["band"], "capped_above_max_threshold")
        self.assertTrue(any("30-day" in n for n in data["notes"]))

    def test_validate_payroll_csv_anonymized_by_default(self) -> None:
        sample = ROOT / "examples" / "sample_payroll.csv"
        resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "validate_payroll_csv",
                    "arguments": {"input_path": str(sample), "period": "2026-12"},
                },
            }
        )
        self.assertFalse(resp["result"]["isError"])
        raw_text = resp["result"]["content"][0]["text"]
        self.assertNotIn("EMP-001", raw_text)
        data = json.loads(raw_text)
        self.assertTrue(data["anonymized"])
        self.assertTrue(data["ok"])
        self.assertEqual(data["total_rows"], 5)

    def test_export_normalized_csv_and_refuse_overwrite(self) -> None:
        sample = ROOT / "examples" / "sample_payroll.csv"
        # Refuse overwrite
        bad = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "export_normalized_payroll_csv",
                    "arguments": {"input_path": str(sample), "output_path": str(sample)},
                },
            }
        )
        self.assertTrue(bad["result"]["isError"])

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "checked.csv"
            ok = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "export_normalized_payroll_csv",
                        "arguments": {
                            "input_path": str(sample),
                            "output_path": str(out),
                            "period": "2026-12",
                        },
                    },
                }
            )
            self.assertFalse(ok["result"]["isError"])
            data = json.loads(ok["result"]["content"][0]["text"])
            self.assertTrue(data["exported"])
            self.assertTrue(out.is_file())
            self.assertNotIn("EMP-001", ok["result"]["content"][0]["text"])

    def test_unknown_tool_and_method(self) -> None:
        t_err = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "submit_to_empf", "arguments": {}},
            }
        )
        self.assertEqual(t_err["error"]["code"], -32602)

        m_err = handle_request({"jsonrpc": "2.0", "id": 8, "method": "nope"})
        self.assertEqual(m_err["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
