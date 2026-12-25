"""Offline unit tests for scripts/mpf_validator.py."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from mpf_validator import (  # noqa: E402
    calculate_monthly_mandatory,
    validate_csv,
    write_normalized_csv,
)


class TestMPFValidator(unittest.TestCase):
    def test_statutory_thresholds(self) -> None:
        # Below $7,100: ER pays 5%, EE exempt
        self.assertEqual(
            calculate_monthly_mandatory(Decimal("6500.00")),
            (Decimal("325.00"), Decimal("0.00")),
        )
        # Exactly $7,100: both pay 5%
        self.assertEqual(
            calculate_monthly_mandatory(Decimal("7100.00")),
            (Decimal("355.00"), Decimal("355.00")),
        )
        # Middle band
        self.assertEqual(
            calculate_monthly_mandatory(Decimal("18000.00")),
            (Decimal("900.00"), Decimal("900.00")),
        )
        # Above $30,000: capped at $1,500 each
        self.assertEqual(
            calculate_monthly_mandatory(Decimal("45000.00")),
            (Decimal("1500.00"), Decimal("1500.00")),
        )
        # Half-up rounding
        self.assertEqual(
            calculate_monthly_mandatory(Decimal("10000.10")),
            (Decimal("500.01"), Decimal("500.01")),
        )

    def test_sample_payroll_passes_with_holiday_warning(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll.csv", period="2026-12")
        self.assertEqual(report.total_rows, 5)
        self.assertEqual(report.valid_rows, 5)
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.total_expected_er, Decimal("4475.00"))
        self.assertEqual(report.total_expected_ee, Decimal("4150.00"))

        summary = report.to_summary_dict(anonymize=True)
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["contribution_due_hint"], "2027-01-10")
        serialized = json.dumps(summary)
        for ref in ("EMP-001", "EMP-002", "EMP-003", "EMP-004", "EMP-005"):
            self.assertNotIn(ref, serialized)

    def test_detects_mismatch_and_invalid_rows(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            p.write_text(
                "employee_ref,status,relevant_income,er_mandatory,ee_mandatory,start_date,termination_date\n"
                "SECRET-EMP-99,E,20000,999,1000,2025-01-01,\n"
                "SECRET-EMP-99,X,-100,,,bad-date,\n",
                encoding="utf-8",
            )
            report = validate_csv(p, period="2026-11")
            self.assertGreater(report.error_count, 0)
            codes = {i.code for i in report.issues}
            self.assertIn("ER_CONTRIBUTION_MISMATCH", codes)
            self.assertIn("DUPLICATE_EMPLOYEE_REF", codes)
            self.assertIn("INVALID_STATUS", codes)
            self.assertIn("INVALID_RELEVANT_INCOME", codes)
            self.assertIn("INVALID_START_DATE", codes)
            self.assertNotIn("SECRET-EMP-99", json.dumps(report.to_summary_dict(anonymize=True)))

    def test_emit_normalized_csv(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll.csv", period="2026-12")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "norm.csv"
            write_normalized_csv(report, out)
            with out.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[2]["expected_er_mandatory_hkd"], "1500.00")
            self.assertEqual(rows[0]["expected_ee_mandatory_hkd"], "0.00")


if __name__ == "__main__":
    unittest.main()
