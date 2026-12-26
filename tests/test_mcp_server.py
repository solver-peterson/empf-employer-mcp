"""Offline unit tests for empf_employer.mcp_server (JSON-RPC 2.0 over stdio)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from empf_employer import __version__
from empf_employer.mcp_server import handle_request

ROOT = Path(__file__).resolve().parents[1]


class TestMCPServer(unittest.TestCase):
    def test_initialize_negotiation_and_list_tools(self) -> None:
        init = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"},
            }
        )
        self.assertEqual(init["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(init["result"]["serverInfo"]["name"], "empf-employer-mcp")
        self.assertEqual(init["result"]["serverInfo"]["version"], __version__)
        self.assertIn("resources", init["result"]["capabilities"])

        self.assertIsNone(handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}))

        listed = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in listed["result"]["tools"]]
        self.assertEqual(
            names,
            [
                "calculate_mpf",
                "check_new_hire_enrolment",
                "check_employee_termination",
                "get_portal_entry_guide",
                "validate_payroll_csv",
                "export_normalized_payroll_csv",
                "inspect_template_headers",
                "draft_mapping_profile",
                "validate_mapping_profile",
                "export_mapped_template_csv",
                "list_employer_guides",
                "get_employer_guide",
                "search_employer_knowledge",
            ],
        )
        for tool in listed["result"]["tools"]:
            self.assertIn("outputSchema", tool)
            self.assertEqual(tool["outputSchema"]["type"], "object")

        res_list = handle_request({"jsonrpc": "2.0", "id": 20, "method": "resources/list"})
        uris = [r["uri"] for r in res_list["result"]["resources"]]
        self.assertIn("empf://guides/who-must-contribute", uris)

        res_read = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 21,
                "method": "resources/read",
                "params": {"uri": "empf://guides/who-must-contribute"},
            }
        )
        self.assertIn("60 calendar days", res_read["result"]["contents"][0]["text"])

    def test_calculate_mpf_with_holiday_evaluation(self) -> None:
        resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "calculate_mpf",
                    "arguments": {
                        "relevant_income_hkd": "20000",
                        "start_date": "2026-01-16",
                        "period": "2026-02",
                    },
                },
            }
        )
        self.assertFalse(resp["result"]["isError"])
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(resp["result"]["structuredContent"], data)
        self.assertEqual(data["contribution_due_date"], "2026-04-10")
        self.assertTrue(data["is_first_contribution_grace"])
        self.assertEqual(data["standard_period_due_date"], "2026-03-10")
        self.assertEqual(data["employer_mandatory_hkd"], "1000.00")
        self.assertEqual(data["employee_mandatory_hkd"], "0.00")
        self.assertEqual(data["band"], "new_hire_contribution_holiday")
        self.assertTrue(data["holiday_evaluation"]["ee_exempt_for_calendar_period"])
        self.assertEqual(data["holiday_evaluation"]["first_calendar_ee_period"], "2026-03")

    def test_validate_and_export_normalized_tools(self) -> None:
        sample = ROOT / "examples" / "sample_payroll.csv"
        val = handle_request(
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
        self.assertFalse(val["result"]["isError"])
        raw = val["result"]["content"][0]["text"]
        self.assertNotIn("EMP-001", raw)
        self.assertTrue(json.loads(raw)["ok"])

        # Refuse overwrite
        bad_exp = handle_request(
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
        self.assertTrue(bad_exp["result"]["isError"])
        self.assertNotIn("structuredContent", bad_exp["result"])

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "norm.csv"
            ok_exp = handle_request(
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
            self.assertFalse(ok_exp["result"]["isError"])
            self.assertTrue(out.is_file())
            self.assertNotIn("EMP-001", ok_exp["result"]["content"][0]["text"])

    def test_inspect_draft_validate_and_export_template_tools(self) -> None:
        sample = ROOT / "examples" / "sample_payroll_aliases.csv"
        profile = ROOT / "examples" / "sample_mapping_profile.json"
        template = ROOT / "examples" / "sample_target_template.csv"

        # 1. Inspect headers only
        insp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "inspect_template_headers",
                    "arguments": {"template_path": str(template)},
                },
            }
        )
        self.assertFalse(insp["result"]["isError"])
        self.assertEqual(json.loads(insp["result"]["content"][0]["text"])["column_count"], 13)

        # 2. Draft mapping profile to temp file
        with tempfile.TemporaryDirectory() as td:
            draft_file = Path(td) / "draft.local.json"
            drafted = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 8,
                    "method": "tools/call",
                    "params": {
                        "name": "draft_mapping_profile",
                        "arguments": {
                            "template_path": str(template),
                            "profile_name": "drafted-local",
                            "output_profile_path": str(draft_file),
                        },
                    },
                }
            )
            self.assertFalse(drafted["result"]["isError"])
            self.assertTrue(draft_file.is_file())

            # 3. Validate existing fictional profile against template
            val_prof = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 9,
                    "method": "tools/call",
                    "params": {
                        "name": "validate_mapping_profile",
                        "arguments": {
                            "profile_path": str(profile),
                            "template_path": str(template),
                        },
                    },
                }
            )
            self.assertFalse(val_prof["result"]["isError"])
            self.assertTrue(json.loads(val_prof["result"]["content"][0]["text"])["ok"])

            # 4. Dry-run export
            dry = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {
                        "name": "export_mapped_template_csv",
                        "arguments": {
                            "input_path": str(sample),
                            "profile_path": str(profile),
                            "template_path": str(template),
                            "period": "2026-12",
                            "dry_run": True,
                        },
                    },
                }
            )
            self.assertFalse(dry["result"]["isError"])
            dry_data = json.loads(dry["result"]["content"][0]["text"])
            self.assertTrue(dry_data["dry_run"])
            self.assertFalse(dry_data["exported"])

            # 5. Refuse overwrite template
            bad = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 11,
                    "method": "tools/call",
                    "params": {
                        "name": "export_mapped_template_csv",
                        "arguments": {
                            "input_path": str(sample),
                            "profile_path": str(profile),
                            "template_path": str(template),
                            "output_path": str(template),
                        },
                    },
                }
            )
            self.assertTrue(bad["result"]["isError"])

            # 6. Real mapped export
            mapped_out = Path(td) / "mapped.csv"
            ok = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 12,
                    "method": "tools/call",
                    "params": {
                        "name": "export_mapped_template_csv",
                        "arguments": {
                            "input_path": str(sample),
                            "profile_path": str(profile),
                            "template_path": str(template),
                            "output_path": str(mapped_out),
                            "period": "2026-12",
                        },
                    },
                }
            )
            self.assertFalse(ok["result"]["isError"])
            raw = ok["result"]["content"][0]["text"]
            self.assertNotIn("FICT-101", raw)
            self.assertNotIn("FICTIONAL_DEMO", raw)
            self.assertTrue(mapped_out.is_file())

    def test_knowledge_base_mcp_tools(self) -> None:
        listed = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 30,
                "method": "tools/call",
                "params": {"name": "list_employer_guides", "arguments": {}},
            }
        )
        self.assertFalse(listed["result"]["isError"])
        self.assertGreaterEqual(json.loads(listed["result"]["content"][0]["text"])["count"], 7)

        got = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 31,
                "method": "tools/call",
                "params": {"name": "get_employer_guide", "arguments": {"guide_id": "income-thresholds"}},
            }
        )
        self.assertFalse(got["result"]["isError"])
        self.assertIn("7,100", got["result"]["content"][0]["text"])

        searched = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 32,
                "method": "tools/call",
                "params": {
                    "name": "search_employer_knowledge",
                    "arguments": {"query": "幾時要供 唔使供"},
                },
            }
        )
        self.assertFalse(searched["result"]["isError"])
        search_data = json.loads(searched["result"]["content"][0]["text"])
        self.assertEqual(search_data["matches"][0]["guide_id"], "who-must-contribute")

    def test_lifecycle_enrolment_termination_and_casual_calc_tools(self) -> None:
        cas = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 40,
                "method": "tools/call",
                "params": {
                    "name": "calculate_mpf",
                    "arguments": {
                        "relevant_income_hkd": "5000",
                        "regime": "casual_industry",
                        "working_days": 5,
                    },
                },
            }
        )
        self.assertFalse(cas["result"]["isError"])
        cas_data = json.loads(cas["result"]["content"][0]["text"])
        self.assertEqual(cas_data["employer_mandatory_hkd"], "250.00")
        self.assertEqual(cas_data["employee_mandatory_hkd"], "250.00")

        enrol = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 41,
                "method": "tools/call",
                "params": {
                    "name": "check_new_hire_enrolment",
                    "arguments": {
                        "start_date": "2026-01-16",
                        "as_of_date": "2026-03-10",
                        "period": "2026-02",
                    },
                },
            }
        )
        self.assertFalse(enrol["result"]["isError"])
        enrol_data = json.loads(enrol["result"]["content"][0]["text"])
        self.assertEqual(enrol_data["enrolment_deadline"], "2026-03-16")
        self.assertEqual(enrol_data["deadline_status"], "due_soon")

        term = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 42,
                "method": "tools/call",
                "params": {
                    "name": "check_employee_termination",
                    "arguments": {
                        "start_date": "2022-01-01",
                        "termination_date": "2026-12-20",
                    },
                },
            }
        )
        self.assertFalse(term["result"]["isError"])
        term_data = json.loads(term["result"]["content"][0]["text"])
        self.assertEqual(term_data["offsetting_transition_status"], "split_pre_and_post_transition")

    def test_get_portal_entry_guide_all_scenarios(self) -> None:
        m = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 50,
                "method": "tools/call",
                "params": {
                    "name": "get_portal_entry_guide",
                    "arguments": {
                        "scenario": "monthly_contribution",
                        "relevant_income_hkd": "20000",
                        "start_date": "2026-01-16",
                        "period": "2026-02",
                    },
                },
            }
        )
        self.assertFalse(m["result"]["isError"])
        m_data = m["result"]["structuredContent"]
        self.assertEqual(m_data, json.loads(m["result"]["content"][0]["text"]))
        by_key = {item["field_key"]: item for item in m_data["field_entries"]}
        self.assertTrue(by_key["eemc"]["leave_blank"])

        nh = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 51,
                "method": "tools/call",
                "params": {
                    "name": "get_portal_entry_guide",
                    "arguments": {
                        "scenario": "new_hire_enrolment",
                        "start_date": "2026-01-16",
                        "as_of_date": "2026-03-10",
                    },
                },
            }
        )
        self.assertFalse(nh["result"]["isError"])
        self.assertEqual(nh["result"]["structuredContent"]["portal_path"]["zh_hant"], "管理僱員 › 加入新僱員")

        tm = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 52,
                "method": "tools/call",
                "params": {
                    "name": "get_portal_entry_guide",
                    "arguments": {
                        "scenario": "employee_termination",
                        "start_date": "2022-01-01",
                        "termination_date": "2026-12-20",
                    },
                },
            }
        )
        self.assertFalse(tm["result"]["isError"])
        self.assertEqual(tm["result"]["structuredContent"]["portal_path"]["zh_hant"], "管理僱員 › 終止僱員受僱")

        bad = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 53,
                "method": "tools/call",
                "params": {
                    "name": "get_portal_entry_guide",
                    "arguments": {"scenario": "invalid"},
                },
            }
        )
        self.assertTrue(bad["result"]["isError"])
        self.assertNotIn("structuredContent", bad["result"])

    def test_jsonrpc_protocol_error_codes(self) -> None:
        self.assertEqual(handle_request("not-a-dict")["error"]["code"], -32600)
        self.assertEqual(handle_request({"jsonrpc": "1.0", "id": 1, "method": "ping"})["error"]["code"], -32600)
        self.assertEqual(handle_request({"jsonrpc": "2.0", "id": 1, "method": "nope"})["error"]["code"], -32601)
        self.assertEqual(
            handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": "submit_to_empf", "arguments": {}},
                }
            )["error"]["code"],
            -32602,
        )


if __name__ == "__main__":
    unittest.main()
