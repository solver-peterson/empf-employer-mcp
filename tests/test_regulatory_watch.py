"""Offline unit tests for scripts/regulatory_watch.py and references/regulatory_watchlist.json."""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from regulatory_watch import (  # noqa: E402
    DEFAULT_WATCHLIST,
    evaluate_source_text,
    render_markdown_report,
    run_watch,
)


class TestRegulatoryWatch(unittest.TestCase):
    def test_offline_watchlist_audit_is_valid_and_fresh(self) -> None:
        report = run_watch(DEFAULT_WATCHLIST, offline_audit=True, today=date(2026, 12, 26))
        self.assertTrue(report["ok"])
        self.assertGreaterEqual(report["total_sources"], 9)
        self.assertEqual(report["flagged_count"], 0)
        md = render_markdown_report(report)
        self.assertIn("mpfa-employees-contributions", md)
        self.assertIn("labour-abolition-portal", md)

    def test_detects_missing_marker_and_staleness(self) -> None:
        sample_source = {
            "id": "mpfa-test",
            "authority": "MPFA",
            "title": "Test",
            "url": "https://www.mpfa.org.hk/test",
            "last_verified": "2026-01-01",
            "expected_markers": ["7,100", "30,000"],
            "linked_modules": ["empf_employer/rules.py"],
        }
        ev = evaluate_source_text(
            sample_source,
            page_text="<html><body>New cap is 8,000 and 35,000</body></html>",
            http_status=200,
            fetch_error=None,
            today=date(2026, 12, 26),
            max_age_days=90,
        )
        self.assertTrue(ev["needs_review"])
        self.assertEqual(ev["missing_markers"], ["7,100", "30,000"])
        self.assertTrue(any("STALE_VERIFICATION" in a for a in ev["alerts"]))
        self.assertTrue(any("MISSING_MARKERS" in a for a in ev["alerts"]))


if __name__ == "__main__":
    unittest.main()
