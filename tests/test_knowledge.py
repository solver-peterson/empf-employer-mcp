"""Offline unit tests for empf_payroll.knowledge (HK Employer & HR MPF Knowledge Base)."""

from __future__ import annotations

import unittest

from empf_payroll.knowledge import (
    GUIDES,
    get_employer_guide,
    get_guide_by_uri,
    list_employer_guides,
    search_employer_knowledge,
)


class TestEmployerKnowledgeBase(unittest.TestCase):
    def test_list_and_get_guides(self) -> None:
        listed = list_employer_guides()
        self.assertEqual(len(listed), len(GUIDES))
        self.assertGreaterEqual(len(listed), 7)

        guide = get_employer_guide("who-must-contribute")
        self.assertIsNotNone(guide)
        self.assertIn("60 calendar days", guide["content_md"])
        self.assertIsNone(get_employer_guide("nonexistent-guide"))

        by_uri = get_guide_by_uri("empf://guides/new-hire-60-and-30-days")
        self.assertIsNotNone(by_uri)
        self.assertEqual(by_uri.guide_id, "new-hire-60-and-30-days")
        self.assertIsNone(get_guide_by_uri("http://example.com/nope"))

    def test_multilingual_and_cantonese_queries_hit_expected_guides(self) -> None:
        # Cantonese: "幾時要供 唔使供" -> who-must-contribute
        r1 = search_employer_knowledge("幾時要供 唔使供")
        self.assertGreater(r1["match_count"], 0)
        self.assertEqual(r1["matches"][0]["guide_id"], "who-must-contribute")

        # New-hire 30-day holiday
        r2 = search_employer_knowledge("新入職 30日免供期 留空")
        self.assertEqual(r2["matches"][0]["guide_id"], "new-hire-60-and-30-days")

        # Income threshold $7,100
        r3 = search_employer_knowledge("月薪少過7100 係咪唔使供")
        self.assertEqual(r3["matches"][0]["guide_id"], "income-thresholds")

        # Contribution day & 5% surcharge
        r4 = search_employer_knowledge("每個月幾號交 遲交附加費")
        self.assertEqual(r4["matches"][0]["guide_id"], "contribution-day-and-surcharge")

        # English termination query
        r5 = search_employer_knowledge("terminated employee last working day")
        self.assertEqual(r5["matches"][0]["guide_id"], "termination-checklist")

        # Error code lookup
        r6 = search_employer_knowledge("ER_CONTRIBUTION_MISMATCH")
        self.assertEqual(r6["matches"][0]["guide_id"], "error-codes-and-privacy")


if __name__ == "__main__":
    unittest.main()
