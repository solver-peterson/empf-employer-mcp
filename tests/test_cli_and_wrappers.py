"""Offline unit tests for unified CLI, backward-compatible scripts/* wrappers, and adapters."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from empf_employer.adapters import LocalBulkUploadAdapter, PayrollPreparationAdapter

ROOT = Path(__file__).resolve().parents[1]


class TestCLIAndAdapters(unittest.TestCase):
    def _run_py(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_module_cli_calc_and_validate(self) -> None:
        proc = self._run_py(
            "-m",
            "empf_employer",
            "calc",
            "--income",
            "45000",
            "--start-date",
            "2026-01-16",
            "--period",
            "2026-02",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["employer_mandatory_hkd"], "1500.00")
        self.assertEqual(data["employee_mandatory_hkd"], "0.00")

        val = self._run_py(
            "-m",
            "empf_employer",
            "validate",
            "--input",
            "examples/sample_payroll.csv",
            "--period",
            "2026-12",
        )
        self.assertEqual(val.returncode, 0, val.stderr)
        self.assertNotIn("EMP-001", val.stdout)
        self.assertTrue(json.loads(val.stdout)["ok"])

        ask = self._run_py("-m", "empf_employer", "ask", "幾時要供 60日")
        self.assertEqual(ask.returncode, 0, ask.stderr)
        self.assertEqual(json.loads(ask.stdout)["matches"][0]["guide_id"], "who-must-contribute")

        guides = self._run_py("-m", "empf_employer", "guides", "--id", "income-thresholds")
        self.assertEqual(guides.returncode, 0, guides.stderr)
        self.assertIn("7,100", guides.stdout)

        enrol = self._run_py(
            "-m", "empf_employer", "enrol-check", "--start-date", "2026-01-16", "--as-of-date", "2026-03-10"
        )
        self.assertEqual(enrol.returncode, 0, enrol.stderr)
        self.assertEqual(json.loads(enrol.stdout)["enrolment_deadline"], "2026-03-16")

        term = self._run_py(
            "-m", "empf_employer", "termination-check", "--start-date", "2022-01-01", "--termination-date", "2026-12-20"
        )
        self.assertEqual(term.returncode, 0, term.stderr)
        self.assertEqual(json.loads(term.stdout)["offsetting_transition_status"], "split_pre_and_post_transition")

        pg = self._run_py(
            "-m",
            "empf_employer",
            "portal-guide",
            "--scenario",
            "monthly_contribution",
            "--income",
            "20000",
            "--start-date",
            "2026-01-16",
            "--period",
            "2026-02",
        )
        self.assertEqual(pg.returncode, 0, pg.stderr)
        pg_data = json.loads(pg.stdout)
        self.assertTrue(pg_data["ok"])
        self.assertTrue({e["field_key"]: e for e in pg_data["field_entries"]}["eemc"]["leave_blank"])

    def test_backward_compatible_script_wrappers(self) -> None:
        p1 = self._run_py(
            "scripts/mpf_validator.py",
            "validate",
            "--input",
            "examples/sample_payroll.csv",
            "--period",
            "2026-12",
            "--anonymize-summary",
        )
        self.assertEqual(p1.returncode, 0, p1.stderr)
        self.assertTrue(json.loads(p1.stdout)["ok"])

        p2 = self._run_py(
            "scripts/template_mapper.py",
            "inspect-template",
            "--template",
            "examples/sample_target_template.csv",
        )
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertEqual(json.loads(p2.stdout)["column_count"], 13)

        p3 = subprocess.run(
            [sys.executable, "scripts/mcp_server.py"],
            cwd=str(ROOT),
            input='{"jsonrpc":"2.0","id":1,"method":"ping"}\n',
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p3.returncode, 0, p3.stderr)
        self.assertEqual(json.loads(p3.stdout.strip())["result"], {})

    def test_local_bulk_upload_adapter_protocol(self) -> None:
        adapter = LocalBulkUploadAdapter()
        self.assertIsInstance(adapter, PayrollPreparationAdapter)
        summary = adapter.prepare_batch(
            input_path=ROOT / "examples" / "sample_payroll_aliases.csv",
            period="2026-12",
        )
        self.assertTrue(summary["ok"])
        self.assertTrue(summary["human_review_required"])
        self.assertNotIn("FICT-101", json.dumps(summary))

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "batch.csv"
            res = adapter.export_mapped_batch(
                input_path=ROOT / "examples" / "sample_payroll_aliases.csv",
                profile_path=ROOT / "examples" / "sample_mapping_profile.json",
                template_path=ROOT / "examples" / "sample_target_template.csv",
                output_path=out,
                period="2026-12",
            )
            self.assertTrue(res["exported"])
            self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
