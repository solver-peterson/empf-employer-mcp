"""Offline unit tests for empf_employer.portal_guide (manual eMPF portal entry companion)."""

from __future__ import annotations

import unittest

from empf_employer.portal_guide import PORTAL_SCENARIOS, build_portal_entry_guide


class TestPortalEntryGuide(unittest.TestCase):
    def test_monthly_contribution_new_hire_holiday_blank_rule(self) -> None:
        guide = build_portal_entry_guide(
            scenario="monthly_contribution",
            relevant_income_hkd="20000",
            start_date="2026-01-16",
            period="2026-02",
        )
        self.assertTrue(guide["ok"])
        self.assertTrue(guide["supported"])
        self.assertTrue(guide["human_review_required"])
        self.assertIn("管理供款 › 提交供款資料／查閱供款期 › 未結算供款", guide["portal_path"]["zh_hant"])
        self.assertEqual(guide["calculation"]["employer_mandatory_hkd"], "1000.00")
        self.assertEqual(guide["calculation"]["employee_mandatory_hkd"], "0.00")
        # First-contribution 60-day grace: day 60 is 2026-03-16 -> due 2026-04-10 (Fri)
        self.assertTrue(guide["calculation"]["is_first_contribution_grace"])
        self.assertEqual(guide["calculation"]["contribution_due_date"], "2026-04-10")
        self.assertEqual(guide["calculation"]["standard_period_due_date"], "2026-03-10")
        self.assertEqual(guide["calculation"]["due_date_weekday_zh_hant"], "五")

        by_key = {item["field_key"]: item for item in guide["field_entries"]}
        self.assertEqual(by_key["relevant_income"]["copy_value"], "20000.00")
        self.assertEqual(by_key["ermc"]["copy_value"], "1000.00")
        self.assertTrue(by_key["eemc"]["leave_blank"])
        self.assertEqual(by_key["eemc"]["copy_value"], "")
        self.assertEqual(by_key["eemc"]["severity"], "warning")
        self.assertIn("留空", by_key["eemc"]["guidance_zh_hant"])

    def test_monthly_contribution_thresholds_and_other_regimes(self) -> None:
        low = build_portal_entry_guide(scenario="monthly_contribution", relevant_income_hkd="6500")
        low_map = {item["field_key"]: item for item in low["field_entries"]}
        self.assertEqual(low_map["ermc"]["value"], "325.00")
        self.assertEqual(low_map["eemc"]["value"], "0.00")
        self.assertEqual(low_map["eemc"]["severity"], "info")

        capped = build_portal_entry_guide(scenario="monthly_contribution", relevant_income_hkd="45000")
        cap_map = {item["field_key"]: item for item in capped["field_entries"]}
        self.assertEqual(cap_map["ermc"]["value"], "1500.00")
        self.assertEqual(cap_map["eemc"]["value"], "1500.00")

        sep = build_portal_entry_guide(
            scenario="monthly_contribution",
            regime="self_employed_yearly",
            relevant_income_hkd="400000",
        )
        sep_map = {item["field_key"]: item for item in sep["field_entries"]}
        self.assertIn("sep_mandatory", sep_map)
        self.assertNotIn("ermc", sep_map)
        self.assertEqual(sep_map["sep_mandatory"]["copy_value"], "18000.00")

        cas = build_portal_entry_guide(
            scenario="monthly_contribution",
            regime="casual_industry",
            relevant_income_hkd="5000",
            working_days=5,
        )
        cas_map = {item["field_key"]: item for item in cas["field_entries"]}
        self.assertEqual(cas_map["ermc"]["copy_value"], "250.00")
        self.assertEqual(cas_map["eemc"]["copy_value"], "250.00")
        self.assertFalse(cas_map["eemc"]["leave_blank"])

    def test_new_hire_enrolment_statuses_and_exemptions(self) -> None:
        due_soon = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-01-16",
            as_of_date="2026-03-10",
            period="2026-02",
        )
        self.assertEqual(due_soon["portal_path"]["zh_hant"], "管理僱員 › 加入新僱員")
        self.assertEqual(due_soon["evaluation"]["deadline_status"], "due_soon")
        dl_entry = {e["field_key"]: e for e in due_soon["field_entries"]}["enrolment_deadline"]
        self.assertEqual(dl_entry["severity"], "warning")
        self.assertGreaterEqual(len(due_soon["evaluation"]["reasons_zh_hant"]), 1)
        self.assertGreaterEqual(len(due_soon["evaluation"]["reasons_zh_hans"]), 1)
        self.assertGreaterEqual(len(due_soon["evaluation"]["checklist_zh_hant"]), 1)
        self.assertGreaterEqual(len(due_soon["evaluation"]["checklist_zh_hans"]), 1)

        overdue = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-01-01",
            as_of_date="2026-04-01",
        )
        self.assertEqual(overdue["evaluation"]["deadline_status"], "overdue")
        ov_entry = {e["field_key"]: e for e in overdue["field_entries"]}["enrolment_deadline"]
        self.assertEqual(ov_entry["severity"], "error")

        on_track = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-03-01",
            as_of_date="2026-03-10",
        )
        self.assertEqual(on_track["evaluation"]["deadline_status"], "on_track")

        helper = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-03-01",
            is_domestic_helper=True,
        )
        self.assertFalse(helper["evaluation"]["enrolment_required"])
        self.assertEqual(helper["field_entries"][0]["severity"], "info")

        age_ex = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-03-01",
            age=17,
        )
        self.assertFalse(age_ex["evaluation"]["enrolment_required"])

        casual = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-03-01",
            employee_category="casual",
            scheme_type="industry_scheme",
        )
        self.assertEqual(casual["evaluation"]["deadline_status"], "day_1_required")

        orso = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-03-01",
            scheme_type="orso",
        )
        self.assertFalse(orso["supported"])
        self.assertEqual(orso["field_entries"][0]["severity"], "error")

    def test_employee_termination_scenarios(self) -> None:
        pre = build_portal_entry_guide(
            scenario="employee_termination",
            start_date="2020-01-01",
            termination_date="2024-12-31",
        )
        self.assertEqual(pre["portal_path"]["zh_hant"], "管理僱員 › 終止僱員受僱")
        self.assertEqual(pre["evaluation"]["offsetting_transition_status"], "pre_transition_only")

        split = build_portal_entry_guide(
            scenario="employee_termination",
            start_date="2022-01-01",
            termination_date="2026-12-20",
        )
        self.assertEqual(split["evaluation"]["offsetting_transition_status"], "split_pre_and_post_transition")
        self.assertEqual(split["evaluation"]["reporting_deadline"], "2027-01-10")
        self.assertTrue(split["evaluation"]["offsetting_summary_zh_hant"])
        self.assertTrue(split["evaluation"]["offsetting_summary_zh_hans"])
        self.assertGreaterEqual(len(split["evaluation"]["final_pay_exclusions_zh_hant"]), 3)
        self.assertGreaterEqual(len(split["evaluation"]["final_pay_exclusions_zh_hans"]), 3)
        self.assertIsNotNone(split["evaluation"]["official_calculator"])
        self.assertIn("op.labour.gov.hk/tc/calculator.html", split["evaluation"]["official_calculator"]["url_tc"])

        under60 = build_portal_entry_guide(
            scenario="employee_termination",
            start_date="2026-03-01",
            termination_date="2026-04-14",
        )
        self.assertEqual(under60["evaluation"]["offsetting_transition_status"], "under_60_days_exempt")
        self.assertIsNone(under60["evaluation"]["official_calculator"])

    def test_voluntary_late_surcharge_breakdown_and_overseas_exemption(self) -> None:
        guide = build_portal_entry_guide(
            scenario="monthly_contribution",
            period="2026-05",
            income_breakdown={"base_salary": "20000", "commission": "5000", "payment_in_lieu_of_notice": "20000"},
            er_voluntary_rate_pct="5",
            ee_voluntary_hkd="500",
            payment_date="2026-06-20",
        )
        c = guide["calculation"]
        self.assertEqual(c["relevant_income_hkd"], "25000.00")
        self.assertEqual(c["employer_voluntary_hkd"], "1250.00")
        self.assertEqual(c["employee_voluntary_hkd"], "500.00")
        self.assertEqual(c["total_mandatory_hkd"], "2500.00")
        self.assertEqual(c["grand_total_hkd"], "4250.00")
        self.assertTrue(c["late_payment"]["is_late"])
        self.assertEqual(c["late_payment"]["surcharge_hkd"], "125.00")  # 5% of 2500 mandatory ONLY
        keys = {e["field_key"] for e in guide["field_entries"]}
        self.assertTrue({"ervc", "eevc", "surcharge_5pct"}.issubset(keys))

        expat = build_portal_entry_guide(
            scenario="new_hire_enrolment",
            start_date="2026-01-01",
            overseas_visa_months=12,
        )
        self.assertFalse(expat["evaluation"]["enrolment_required"])
        self.assertIn("13", expat["evaluation"]["reasons_zh_hant"][0])

        post = build_portal_entry_guide(
            scenario="employee_termination",
            start_date="2025-06-01",
            termination_date="2026-12-20",
        )
        self.assertEqual(post["evaluation"]["offsetting_transition_status"], "post_transition_only_no_ermc_offset")

        casual = build_portal_entry_guide(
            scenario="employee_termination",
            start_date="2026-01-01",
            termination_date="2026-01-10",
            scheme_type="industry_scheme",
            employee_category="casual",
        )
        self.assertFalse(casual["evaluation"]["reporting_required_to_empf"])
        cas_keys = {e["field_key"] for e in casual["field_entries"]}
        self.assertIn("reporting_not_required", cas_keys)

        orso = build_portal_entry_guide(
            scenario="employee_termination",
            start_date="2022-01-01",
            termination_date="2026-12-20",
            scheme_type="orso",
        )
        self.assertFalse(orso["supported"])

    def test_invalid_inputs_raise_value_error(self) -> None:
        self.assertEqual(
            PORTAL_SCENARIOS,
            frozenset({"monthly_contribution", "new_hire_enrolment", "employee_termination"}),
        )
        with self.assertRaises(ValueError):
            build_portal_entry_guide(scenario="auto_login")
        with self.assertRaises(ValueError):
            build_portal_entry_guide(scenario="monthly_contribution", relevant_income_hkd="-10")
        with self.assertRaises(ValueError):
            build_portal_entry_guide(scenario="new_hire_enrolment", start_date="2026-02-31")
        with self.assertRaises(ValueError):
            build_portal_entry_guide(
                scenario="employee_termination",
                start_date="2026-05-01",
                termination_date="2026-04-01",
            )


if __name__ == "__main__":
    unittest.main()
