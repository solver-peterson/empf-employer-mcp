"""Offline unit tests for empf_employer.knowledge (12 source-pinned guides + custom local dir)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from empf_employer.knowledge import (
    GUIDES,
    get_employer_guide,
    get_guide_by_uri,
    list_employer_guides,
    search_employer_knowledge,
)


class TestEmployerKnowledgeBase(unittest.TestCase):
    def test_all_guides_have_verified_metadata_and_specific_urls(self) -> None:
        listed = list_employer_guides()
        self.assertEqual(len(listed), len(GUIDES))
        self.assertGreaterEqual(len(listed), 12)
        for item in listed:
            self.assertTrue(item["last_verified"])
            self.assertTrue(item["statutory_basis"])
            self.assertGreaterEqual(len(item["sources"]), 1)
            self.assertTrue(item["category"])
            self.assertTrue(item["title_zh_hans"])
            self.assertTrue(item["summary_zh_hant"])
            self.assertTrue(item["summary_zh_hans"])
            self.assertGreaterEqual(len(item["key_points_zh_hant"]), 2)
            self.assertGreaterEqual(len(item["key_points_zh_hans"]), 2)

        guide = get_employer_guide("directors-and-self-employed")
        self.assertIsNotNone(guide)
        self.assertIn("85,200", guide["content_md"])
        self.assertIn("18,000", guide["content_md"])
        self.assertIsNone(get_employer_guide("nonexistent-guide"))

        by_uri = get_guide_by_uri("empf://guides/abolition-of-mpf-offsetting")
        self.assertIsNotNone(by_uri)
        self.assertEqual(by_uri.guide_id, "abolition-of-mpf-offsetting")

    def test_multilingual_and_cantonese_queries_hit_expected_guides(self) -> None:
        self.assertEqual(
            search_employer_knowledge("幾時要供 唔使供")["matches"][0]["guide_id"],
            "who-must-contribute",
        )
        self.assertEqual(
            search_employer_knowledge("老闆 董事袍金 自僱")["matches"][0]["guide_id"],
            "directors-and-self-employed",
        )
        self.assertEqual(
            search_employer_knowledge("飲食 行業計劃 臨時工 級別表")["matches"][0]["guide_id"],
            "non-monthly-and-casual-schemes",
        )
        self.assertEqual(
            search_employer_knowledge("代通知金 遣散費 計唔計")["matches"][0]["guide_id"],
            "relevant-income-inclusions",
        )
        self.assertEqual(
            search_employer_knowledge("取消對沖 2025年5月1日")["matches"][0]["guide_id"],
            "abolition-of-mpf-offsetting",
        )
        self.assertEqual(
            search_employer_knowledge("邊間受託人 ORSO 支援")["matches"][0]["guide_id"],
            "supported-schemes-and-scope",
        )

    def test_optional_extra_local_knowledge_dir(self) -> None:
        prev = os.environ.get("EMPF_EXTRA_KNOWLEDGE_DIR")
        try:
            with tempfile.TemporaryDirectory() as td:
                md = Path(td) / "company-vc-policy.md"
                md.write_text(
                    "---\n"
                    "title: Company Voluntary Policy\n"
                    "keywords: company_vc_custom, topup\n"
                    "last_verified: 2026-12-26\n"
                    "---\n"
                    "# Custom Voluntary Contribution Rule\nInternal topup policy.\n",
                    encoding="utf-8",
                )
                os.environ["EMPF_EXTRA_KNOWLEDGE_DIR"] = td
                guide = get_employer_guide("local-company-vc-policy")
                self.assertIsNotNone(guide)
                self.assertEqual(guide["title_en"], "Company Voluntary Policy")
                res = search_employer_knowledge("company_vc_custom")
                self.assertEqual(res["matches"][0]["guide_id"], "local-company-vc-policy")
        finally:
            if prev is None:
                os.environ.pop("EMPF_EXTRA_KNOWLEDGE_DIR", None)
            else:
                os.environ["EMPF_EXTRA_KNOWLEDGE_DIR"] = prev


if __name__ == "__main__":
    unittest.main()
