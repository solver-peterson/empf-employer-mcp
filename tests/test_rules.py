"""Offline unit tests for empf_employer.rules (all 5 regimes, enrolment, termination, offsetting)."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from empf_employer.rules import (
    HK_PUBLIC_HOLIDAYS,
    calculate_casual_industry_mandatory,
    calculate_monthly_mandatory,
    calculate_mpf_by_regime,
    calculate_non_monthly_mandatory,
    calculate_self_employed_mandatory,
    calculate_voluntary_contributions,
    compute_relevant_income_breakdown,
    evaluate_employee_termination,
    evaluate_late_payment_surcharge,
    evaluate_new_hire_enrolment,
    evaluate_new_hire_holiday,
    get_staleness_warning,
    next_contribution_due_date,
    parse_hkd,
    parse_iso_date,
    period_bounds,
    resolve_contribution_due_date,
    shift_to_next_hk_business_day,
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

        capped = calculate_monthly_mandatory(Decimal("45000.00"))
        self.assertEqual(capped.employer_mandatory, Decimal("1500.00"))
        self.assertEqual(capped.employee_mandatory, Decimal("1500.00"))
        self.assertTrue(len(capped.official_sources) >= 1)

        rounded = calculate_monthly_mandatory(Decimal("10000.10"))
        self.assertEqual(rounded.employer_mandatory, Decimal("500.01"))
        self.assertEqual(rounded.employee_mandatory, Decimal("500.01"))

        with self.assertRaises(ValueError):
            calculate_monthly_mandatory(Decimal("-1"))

    def test_non_monthly_mpfa_weekly_example(self) -> None:
        # MPFA official 7-day weekly example: min = $1,960, max = $7,000, cap = $350
        below = calculate_non_monthly_mandatory(Decimal("1500"), 7)
        self.assertEqual(below.employer_mandatory, Decimal("75.00"))
        self.assertEqual(below.employee_mandatory, Decimal("0.00"))

        at_min = calculate_non_monthly_mandatory(Decimal("1960"), 7)
        self.assertEqual(at_min.employer_mandatory, Decimal("98.00"))
        self.assertEqual(at_min.employee_mandatory, Decimal("98.00"))

        capped = calculate_non_monthly_mandatory(Decimal("9000"), 7)
        self.assertEqual(capped.employer_mandatory, Decimal("350.00"))
        self.assertEqual(capped.employee_mandatory, Decimal("350.00"))

    def test_self_employed_monthly_and_yearly(self) -> None:
        m_low = calculate_self_employed_mandatory(Decimal("6000"), cycle="monthly")
        self.assertEqual(m_low.employer_mandatory, Decimal("0.00"))
        self.assertEqual(m_low.employee_mandatory, Decimal("0.00"))

        y_low = calculate_self_employed_mandatory(Decimal("85199.99"), cycle="yearly")
        self.assertEqual(y_low.employee_mandatory, Decimal("0.00"))

        y_mid = calculate_self_employed_mandatory(Decimal("200000"), cycle="yearly")
        self.assertEqual(y_mid.employee_mandatory, Decimal("10000.00"))

        y_cap = calculate_self_employed_mandatory(Decimal("500000"), cycle="yearly")
        self.assertEqual(y_cap.employee_mandatory, Decimal("18000.00"))
        self.assertEqual(y_cap.employer_mandatory, Decimal("0.00"))

    def test_industry_scheme_casual_all_9_brackets_and_mpfa_ms_a_example(self) -> None:
        expected_daily = [
            ("200", "10.00", "0.00"),
            ("279.99", "10.00", "0.00"),
            ("280", "15.00", "15.00"),
            ("350", "20.00", "20.00"),
            ("450", "25.00", "25.00"),
            ("550", "30.00", "30.00"),
            ("650", "35.00", "35.00"),
            ("750", "40.00", "40.00"),
            ("850", "45.00", "45.00"),
            ("950", "50.00", "50.00"),
            ("1800", "50.00", "50.00"),
        ]
        for inc, er, ee in expected_daily:
            res = calculate_casual_industry_mandatory(Decimal(inc), working_days=1)
            self.assertEqual(res.employer_mandatory, Decimal(er), f"daily={inc}")
            self.assertEqual(res.employee_mandatory, Decimal(ee), f"daily={inc}")

        # MPFA official Ms A example: Week 1 $5,000 / 5 days -> $250 each; Week 2 $2,000 / 2 days -> $100 each
        wk1 = calculate_mpf_by_regime(Decimal("5000"), regime="casual_industry", working_days=5)
        self.assertEqual(wk1.employer_mandatory, Decimal("250.00"))
        self.assertEqual(wk1.employee_mandatory, Decimal("250.00"))

        wk2 = calculate_mpf_by_regime(Decimal("2000"), regime="casual_industry", working_days=2)
        self.assertEqual(wk2.employer_mandatory, Decimal("100.00"))
        self.assertEqual(wk2.employee_mandatory, Decimal("100.00"))

    def test_30_day_holiday_mpfa_official_example(self) -> None:
        ev_jan = evaluate_new_hire_holiday(date(2026, 1, 16), period="2026-01")
        self.assertEqual(ev_jan.day_30_date, date(2026, 2, 14))
        self.assertEqual(ev_jan.first_calendar_ee_period, "2026-03")
        self.assertTrue(ev_jan.ee_exempt_for_calendar_period)

        res_feb = calculate_monthly_mandatory(Decimal("20000"), start_date=date(2026, 1, 16), period="2026-02")
        self.assertEqual(res_feb.employer_mandatory, Decimal("1000.00"))
        self.assertEqual(res_feb.employee_mandatory, Decimal("0.00"))

        res_mar = calculate_monthly_mandatory(Decimal("20000"), start_date=date(2026, 1, 16), period="2026-03")
        self.assertEqual(res_mar.employee_mandatory, Decimal("1000.00"))

    def test_new_hire_enrolment_routing_and_60_day_deadline(self) -> None:
        # Regular employee: 60th day inclusive = start + 59 days
        reg = evaluate_new_hire_enrolment(
            date(2026, 1, 16),
            age=30,
            as_of_date=date(2026, 3, 10),
            period="2026-02",
        )
        self.assertTrue(reg.supported)
        self.assertTrue(reg.enrolment_required)
        self.assertEqual(reg.enrolment_deadline, date(2026, 3, 16))
        self.assertEqual(reg.days_until_deadline, 6)
        self.assertEqual(reg.deadline_status, "due_soon")
        self.assertEqual(reg.recommended_regime, "regular_monthly")

        # Overdue
        overdue = evaluate_new_hire_enrolment(date(2026, 1, 1), as_of_date=date(2026, 4, 1))
        self.assertEqual(overdue.deadline_status, "overdue")

        # Exemptions: under 18, 65+, domestic helper, <60 days
        self.assertFalse(evaluate_new_hire_enrolment(date(2026, 1, 1), age=17).enrolment_required)
        self.assertFalse(evaluate_new_hire_enrolment(date(2026, 1, 1), age=65).enrolment_required)
        self.assertFalse(evaluate_new_hire_enrolment(date(2026, 1, 1), is_domestic_helper=True).enrolment_required)
        self.assertFalse(evaluate_new_hire_enrolment(date(2026, 1, 1), expected_duration_days=45).enrolment_required)

        # Casual Industry Scheme: Day 1 required, NO holiday
        casual = evaluate_new_hire_enrolment(
            date(2026, 5, 1),
            employee_category="casual",
            scheme_type="industry_scheme",
        )
        self.assertTrue(casual.enrolment_required)
        self.assertEqual(casual.recommended_regime, "casual_industry")
        self.assertEqual(casual.deadline_status, "day_1_required")
        self.assertIsNone(casual.holiday)

        # ORSO explicitly unsupported
        orso = evaluate_new_hire_enrolment(date(2026, 5, 1), scheme_type="orso")
        self.assertFalse(orso.supported)
        self.assertEqual(orso.recommended_regime, "unsupported_orso")

    def test_employee_termination_and_2025_05_01_offsetting(self) -> None:
        # Split pre & post transition
        split = evaluate_employee_termination(date(2022, 1, 1), date(2026, 12, 20))
        self.assertTrue(split.supported)
        self.assertTrue(split.reporting_required_to_empf)
        self.assertEqual(split.reporting_deadline, "2027-01-10")
        self.assertEqual(split.offsetting_transition_status, "split_pre_and_post_transition")

        # Post-transition only (hired on or after 1 May 2025)
        post = evaluate_employee_termination(date(2025, 5, 1), date(2026, 11, 30))
        self.assertEqual(post.offsetting_transition_status, "post_transition_only_no_ermc_offset")
        self.assertEqual(post.reporting_deadline, "2026-12-10")

        # Pre-transition only
        pre = evaluate_employee_termination(date(2020, 1, 1), date(2025, 4, 30))
        self.assertEqual(pre.offsetting_transition_status, "pre_transition_only")

        # Industry scheme casual employee: termination notification NOT required to eMPF
        cas = evaluate_employee_termination(
            date(2026, 5, 1),
            date(2026, 5, 10),
            scheme_type="industry_scheme",
            employee_category="casual",
        )
        self.assertFalse(cas.reporting_required_to_empf)
        self.assertIsNone(cas.reporting_deadline)

        # ORSO unsupported
        self.assertFalse(evaluate_employee_termination(date(2024, 1, 1), date(2026, 1, 1), scheme_type="orso").supported)

    def test_period_bounds_due_dates_and_parsers(self) -> None:
        self.assertEqual(period_bounds("2024-02"), (date(2024, 2, 1), date(2024, 2, 29)))
        due, note = next_contribution_due_date("2026-12")
        self.assertEqual(due, "2027-01-10")
        self.assertIn("Sunday", note or "")

        self.assertEqual(parse_hkd("HK$ 12,345.675"), Decimal("12345.68"))
        self.assertIsNone(parse_hkd("NaN"))
        self.assertIsNone(parse_iso_date("2026-02-31"))

    def test_staleness_warning_triggers_after_180_days(self) -> None:
        self.assertIsNone(get_staleness_warning(today=date(2026, 12, 26), basis_as_of="2026-12-26"))
        self.assertIsNone(get_staleness_warning(today=date(2027, 6, 24), basis_as_of="2026-12-26"))
        warn = get_staleness_warning(today=date(2027, 7, 1), basis_as_of="2026-12-26")
        self.assertIsNotNone(warn)
        self.assertIn("empf-employer-mcp", warn or "")

    def test_hk_holidays_and_new_hire_first_contribution_grace(self) -> None:
        self.assertIn(date(2026, 10, 1), HK_PUBLIC_HOLIDAYS)
        self.assertIn(date(2027, 2, 9), HK_PUBLIC_HOLIDAYS)
        # 2027-01-10 is Sunday -> shifts to 2027-01-11
        shifted, reasons = shift_to_next_hk_business_day(date(2027, 1, 10))
        self.assertEqual(shifted, date(2027, 1, 11))
        self.assertTrue(len(reasons) == 1)

        # 2026-04-03 (Good Friday) -> skips Fri, Sat (Apr 4), Sun (Apr 5), Mon (Apr 6), Tue (Apr 7) -> Wed Apr 8!
        easter_shift, _ = shift_to_next_hk_business_day(date(2026, 4, 3))
        self.assertEqual(easter_shift, date(2026, 4, 8))

        # New hire 2026-01-16, period 2026-02 -> 60th day is 2026-03-16 -> first due date 2026-04-10
        grace = resolve_contribution_due_date("2026-02", start_date=date(2026, 1, 16), regime="regular_monthly")
        self.assertTrue(grace["is_first_contribution_grace"])
        self.assertEqual(grace["day_60_date"], "2026-03-16")
        self.assertEqual(grace["effective_due_date"], "2026-04-10")
        self.assertEqual(grace["standard_effective_due_date"], "2026-03-10")

        # Existing employee (period 2026-05 > 2026-03) -> standard 2026-06-10
        std = resolve_contribution_due_date("2026-05", start_date=date(2026, 1, 16), regime="regular_monthly")
        self.assertFalse(std["is_first_contribution_grace"])
        self.assertEqual(std["effective_due_date"], "2026-06-10")

    def test_voluntary_contributions_and_tax_cap(self) -> None:
        vc_pct = calculate_voluntary_contributions(
            Decimal("40000"),
            er_voluntary_rate_pct="10",
            ee_voluntary_rate_pct="5",
            er_mandatory_hkd=Decimal("1500.00"),
        )
        self.assertEqual(vc_pct["employer_voluntary_hkd"], "4000.00")
        self.assertEqual(vc_pct["employee_voluntary_hkd"], "2000.00")
        self.assertFalse(vc_pct["exceeds_15pct_tax_deduction_cap"])

        vc_over = calculate_voluntary_contributions(
            Decimal("20000"),
            er_voluntary_hkd="2500",
            er_mandatory_hkd=Decimal("1000.00"),
        )
        self.assertTrue(vc_over["exceeds_15pct_tax_deduction_cap"])  # 3500 > 3000

        with self.assertRaises(ValueError):
            calculate_voluntary_contributions(
                Decimal("20000"),
                er_voluntary_hkd="500",
                er_voluntary_rate_pct="5",
            )

    def test_late_surcharge_excludes_voluntary(self) -> None:
        on_time = evaluate_late_payment_surcharge(
            mandatory_total=Decimal("2000.00"),
            effective_due_date=date(2026, 4, 10),
            payment_date=date(2026, 4, 10),
            voluntary_total=Decimal("1000.00"),
        )
        self.assertFalse(on_time["is_late"])
        self.assertEqual(on_time["surcharge_hkd"], "0.00")

        late = evaluate_late_payment_surcharge(
            mandatory_total=Decimal("2000.00"),
            effective_due_date=date(2026, 4, 10),
            payment_date=date(2026, 4, 25),
            voluntary_total=Decimal("1000.00"),
        )
        self.assertTrue(late["is_late"])
        self.assertEqual(late["days_late"], 15)
        self.assertEqual(late["surcharge_hkd"], "100.00")  # 5% of 2000 ONLY, NOT 3000
        self.assertEqual(late["total_payable_with_surcharge_hkd"], "3100.00")

    def test_income_breakdown_under_60_termination_and_overseas_exempt(self) -> None:
        bd = compute_relevant_income_breakdown(
            {
                "base_salary": "18000",
                "commission": "2000",
                "allowances": "500",
                "payment_in_lieu_of_notice": "18000",
                "severance_payment": "30000",
            }
        )
        self.assertEqual(bd["relevant_income_hkd"], "20500.00")
        self.assertEqual(bd["excluded_total_hkd"], "48000.00")

        short_term = evaluate_employee_termination(date(2026, 3, 1), date(2026, 4, 14))
        self.assertTrue(short_term.supported)
        self.assertFalse(short_term.reporting_required_to_empf)
        self.assertEqual(short_term.offsetting_transition_status, "under_60_days_exempt")

        # Casual Industry Scheme < 60 days still NOT exempt under under_60_days_exempt
        cas_short = evaluate_employee_termination(
            date(2026, 3, 1),
            date(2026, 3, 5),
            scheme_type="industry_scheme",
            employee_category="casual",
        )
        self.assertNotEqual(cas_short.offsetting_transition_status, "under_60_days_exempt")

        visa_ex = evaluate_new_hire_enrolment(date(2026, 1, 1), overseas_visa_months=12)
        self.assertFalse(visa_ex.enrolment_required)
        self.assertEqual(visa_ex.recommended_regime, "exempt_overseas_13_months")

        visa_req = evaluate_new_hire_enrolment(date(2026, 1, 1), overseas_visa_months=18)
        self.assertTrue(visa_req.enrolment_required)

        os_ret = evaluate_new_hire_enrolment(date(2026, 1, 1), has_overseas_retirement_scheme=True)
        self.assertFalse(os_ret.enrolment_required)
        self.assertEqual(os_ret.recommended_regime, "exempt_overseas_retirement_scheme")


if __name__ == "__main__":
    unittest.main()
