"""Offline unit tests for empf_payroll.rules (statutory thresholds, holiday math, due dates)."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from empf_payroll.rules import (
    calculate_monthly_mandatory,
    evaluate_new_hire_holiday,
    next_contribution_due_date,
    parse_hkd,
    parse_iso_date,
    period_bounds,
)


class TestMPFRules(unittest.TestCase):
    def test_statutory_bands_and_rounding(self) -> None:
        below = calculate_monthly_mandatory(Decimal("6500.00"))
        self.assertEqual(below.employer_mandatory, Decimal("325.00"))
        self.assertEqual(below.employee_mandatory, Decimal("0.00"))
        self.assertEqual(below.band, "below_min_threshold")

        exact_min = calculate_monthly_mandatory(Decimal("7100.00"))
        self.assertEqual(exact_min.employer_mandatory, Decimal("355.00"))
        self.assertEqual(exact_min.employee_mandatory, Decimal("355.00"))
        self.assertEqual(exact_min.band, "standard_5_percent")

        mid = calculate_monthly_mandatory(Decimal("18000.00"))
        self.assertEqual(mid.employer_mandatory, Decimal("900.00"))
        self.assertEqual(mid.employee_mandatory, Decimal("900.00"))

        exact_max = calculate_monthly_mandatory(Decimal("30000.00"))
        self.assertEqual(exact_max.employer_mandatory, Decimal("1500.00"))
        self.assertEqual(exact_max.employee_mandatory, Decimal("1500.00"))

        capped = calculate_monthly_mandatory(Decimal("45000.00"))
        self.assertEqual(capped.employer_mandatory, Decimal("1500.00"))
        self.assertEqual(capped.employee_mandatory, Decimal("1500.00"))
        self.assertEqual(capped.band, "capped_above_max_threshold")

        rounded = calculate_monthly_mandatory(Decimal("10000.10"))
        self.assertEqual(rounded.employer_mandatory, Decimal("500.01"))
        self.assertEqual(rounded.employee_mandatory, Decimal("500.01"))

        with self.assertRaises(ValueError):
            calculate_monthly_mandatory(Decimal("-1"))

    def test_30_day_holiday_mpfa_official_example(self) -> None:
        # MPFA official example: hired 16 Jan -> 30th day is 14 Feb -> exempt Jan & Feb -> EE starts 1 Mar
        ev_jan = evaluate_new_hire_holiday(date(2026, 1, 16), period="2026-01")
        self.assertEqual(ev_jan.day_30_date, date(2026, 2, 14))
        self.assertEqual(ev_jan.first_calendar_ee_period, "2026-03")
        self.assertTrue(ev_jan.ee_exempt_for_calendar_period)

        ev_feb = evaluate_new_hire_holiday(date(2026, 1, 16), period="2026-02")
        self.assertTrue(ev_feb.ee_exempt_for_calendar_period)

        ev_mar = evaluate_new_hire_holiday(date(2026, 1, 16), period="2026-03")
        self.assertFalse(ev_mar.ee_exempt_for_calendar_period)

        # Calculate with start_date + period applies calendar-month exemption cleanly
        res_feb = calculate_monthly_mandatory(
            Decimal("20000"),
            start_date=date(2026, 1, 16),
            period="2026-02",
        )
        self.assertEqual(res_feb.employer_mandatory, Decimal("1000.00"))
        self.assertEqual(res_feb.employee_mandatory, Decimal("0.00"))
        self.assertEqual(res_feb.band, "new_hire_contribution_holiday")

        res_mar = calculate_monthly_mandatory(
            Decimal("20000"),
            start_date=date(2026, 1, 16),
            period="2026-03",
        )
        self.assertEqual(res_mar.employee_mandatory, Decimal("1000.00"))

    def test_30_day_holiday_edge_dates(self) -> None:
        # Start 1 Jan -> day 30 is 30 Jan -> Jan 31 incomplete -> starts Feb
        self.assertEqual(evaluate_new_hire_holiday(date(2026, 1, 1)).first_calendar_ee_period, "2026-02")
        # Start 2 Jan -> day 30 is 31 Jan -> starts Feb
        self.assertEqual(evaluate_new_hire_holiday(date(2026, 1, 2)).first_calendar_ee_period, "2026-02")
        # Start 1 Feb (28-day month) -> day 30 is 2 Mar -> starts Apr
        self.assertEqual(evaluate_new_hire_holiday(date(2026, 2, 1)).first_calendar_ee_period, "2026-04")
        # Start 1 Apr (30-day month) -> day 30 is 30 Apr -> starts May
        self.assertEqual(evaluate_new_hire_holiday(date(2026, 4, 1)).first_calendar_ee_period, "2026-05")

    def test_period_bounds_and_due_date_weekend_note(self) -> None:
        self.assertEqual(period_bounds("2026-02"), (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(period_bounds("2024-02"), (date(2024, 2, 1), date(2024, 2, 29)))

        # 2026-12 -> due 2027-01-10 (Sunday -> shifts to at least 2027-01-11)
        due, note = next_contribution_due_date("2026-12")
        self.assertEqual(due, "2027-01-10")
        self.assertIsNotNone(note)
        self.assertIn("Sunday", note or "")
        self.assertIn("2027-01-11", note or "")

        # 2026-11 -> due 2026-12-10 (Thursday -> no weekend shift)
        due2, note2 = next_contribution_due_date("2026-11")
        self.assertEqual(due2, "2026-12-10")
        self.assertIsNone(note2)

    def test_parsers_reject_invalid_values(self) -> None:
        self.assertEqual(parse_hkd("HK$ 12,345.675"), Decimal("12345.68"))
        self.assertIsNone(parse_hkd("NaN"))
        self.assertIsNone(parse_hkd("Infinity"))
        self.assertIsNone(parse_hkd(""))

        self.assertEqual(parse_iso_date("2026-12-31"), date(2026, 12, 31))
        self.assertIsNone(parse_iso_date("2026-02-31"))  # Real calendar validation!
        self.assertIsNone(parse_iso_date("2026-13-01"))
        self.assertIsNone(parse_iso_date("2026/12/31"))


if __name__ == "__main__":
    unittest.main()
