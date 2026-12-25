"""Offline unit tests for empf_employer.validator and empf_employer.privacy."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from empf_employer.privacy import serialize_validation_report
from empf_employer.validator import validate_csv, write_normalized_csv

ROOT = Path(__file__).resolve().parents[1]


class TestPayrollValidator(unittest.TestCase):
    def test_sample_payroll_passes_and_anonymizes_strictly(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll.csv", period="2026-12")
        self.assertEqual(report.total_rows, 5)
        self.assertEqual(report.valid_rows, 5)
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.total_expected_er, Decimal("4475.00"))
        self.assertEqual(report.total_expected_ee, Decimal("4150.00"))
        self.assertEqual(report.total_effective_ee, Decimal("3150.00"))

        summary = serialize_validation_report(report, anonymize=True)
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["contribution_due_hint"], "2027-01-10")
        self.assertTrue(summary["anonymized"])
        serialized = json.dumps(summary)
        for ref in ("EMP-001", "EMP-002", "EMP-003", "EMP-004", "EMP-005"):
            self.assertNotIn(ref, serialized)
        for issue in summary["issues"]:
            self.assertNotIn("message", issue)

    def test_flexible_header_aliases_and_voluntary_contributions(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll_aliases.csv", period="2026-12")
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.valid_rows, 4)
        self.assertEqual(report.total_er_voluntary, Decimal("500.00"))
        self.assertEqual(report.total_ee_voluntary, Decimal("500.00"))
        self.assertEqual(report.resolved_headers["employee_ref"], "Staff No")
        self.assertEqual(report.resolved_headers["relevant_income"], "Relevant Income (HKD)")
        self.assertEqual(report.resolved_headers["er_voluntary"], "ERVC")

        summary = serialize_validation_report(report, anonymize=True)
        self.assertEqual(summary["totals_hkd"]["employer_voluntary"], "500.00")
        self.assertNotIn("FICT-101", json.dumps(summary))

    def test_detects_calendar_dates_cross_field_formula_and_mismatches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            p.write_text(
                "employee_ref,status,relevant_income,er_mandatory,ee_mandatory,start_date,termination_date\n"
                "=EVIL-REF,E,20000,999,1000,2025-01-01,\n"
                "SECRET-99,X,-100,,,2026-02-31,\n"
                "SECRET-99,T,15000,750,750,2026-06-01,2026-05-01\n"
                "OLD-NEW-HIRE,N,20000,1000,0.00,2026-01-16,\n",
                encoding="utf-8",
            )
            report = validate_csv(p, period="2026-12")
            codes = {i.code for i in report.issues}
            self.assertIn("POTENTIAL_CSV_FORMULA", codes)
            self.assertIn("ER_CONTRIBUTION_MISMATCH", codes)
            self.assertIn("INVALID_STATUS", codes)
            self.assertIn("INVALID_RELEVANT_INCOME", codes)
            self.assertIn("INVALID_START_DATE", codes)  # 2026-02-31 rejected!
            self.assertIn("DUPLICATE_EMPLOYEE_REF", codes)
            self.assertIn("TERMINATION_BEFORE_START", codes)
            # OLD-NEW-HIRE hired 2026-01-16 is well past 30-day holiday in 2026-12 -> EE mismatch error
            self.assertIn("EE_CONTRIBUTION_MISMATCH", codes)

            anon = json.dumps(serialize_validation_report(report, anonymize=True))
            for secret in ("=EVIL-REF", "SECRET-99", "OLD-NEW-HIRE"):
                self.assertNotIn(secret, anon)

    def test_write_normalized_csv_includes_period_bounds_and_voluntary(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll_aliases.csv", period="2026-12")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "norm.csv"
            write_normalized_csv(report, out)
            with out.open("r", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[1]["period_start_date"], "2026-12-01")
            self.assertEqual(rows[1]["period_end_date"], "2026-12-31")
            self.assertEqual(rows[1]["er_voluntary_hkd"], "500.00")
            self.assertEqual(rows[2]["effective_ee_mandatory_hkd"], "0.00")
            self.assertEqual(rows[2]["expected_ee_mandatory_hkd"], "1000.00")


if __name__ == "__main__":
    unittest.main()
