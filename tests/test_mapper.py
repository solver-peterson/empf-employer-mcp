"""Offline unit tests for empf_employer.mapper."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from empf_employer.mapper import (
    TemplateMappingError,
    draft_mapping_profile,
    inspect_csv_template,
    load_mapping_profile,
    map_to_template_csv,
    profile_from_dict,
    validate_mapping_profile,
)
from empf_employer.privacy import serialize_mapping_result, serialize_template_inspection
from empf_employer.validator import validate_csv

ROOT = Path(__file__).resolve().parents[1]


class TestTemplateMapper(unittest.TestCase):
    def test_inspect_reads_headers_only_and_never_leaks_preamble_or_rows(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tpl = Path(td) / "tpl.csv"
            tpl.write_text(
                "SECRET-EMPLOYER-ACCOUNT-88888\n"
                "Col A,Col B,Col C,Col B,\n"
                "SECRET-NAME,A123456(7),99999.00,DO-NOT-READ,X\n",
                encoding="utf-8-sig",
            )
            insp = inspect_csv_template(tpl, header_row_index=2)
            payload = serialize_template_inspection(insp)
            self.assertTrue(payload["has_utf8_bom"])
            self.assertEqual(payload["preamble_row_count"], 1)
            self.assertEqual(payload["column_count"], 5)
            self.assertEqual(payload["duplicate_headers"], ["Col B"])
            self.assertEqual(payload["empty_header_indices"], [5])
            serialized = json.dumps(payload)
            for secret in ("SECRET-EMPLOYER-ACCOUNT-88888", "SECRET-NAME", "A123456(7)", "DO-NOT-READ"):
                self.assertNotIn(secret, serialized)

    def test_draft_mapping_profile_suggests_known_headers(self) -> None:
        draft = draft_mapping_profile(
            ROOT / "examples" / "sample_target_template.csv",
            profile_name="draft-demo",
        )
        self.assertTrue(draft["ok"])
        fmap = draft["profile_draft"]["field_map"]
        self.assertEqual(fmap["employee_ref"], "Demo Staff Ref")
        self.assertEqual(fmap["relevant_income_hkd"], "Demo Relevant Income")
        self.assertEqual(fmap["effective_er_mandatory_hkd"], "Demo ERMC")
        self.assertEqual(fmap["effective_ee_mandatory_hkd"], "Demo EEMC")
        self.assertEqual(fmap["er_voluntary_hkd"], "Demo ERVC")
        self.assertEqual(fmap["ee_voluntary_hkd"], "Demo EEVC")
        self.assertIn("Demo Manual Review Note", draft["unmapped_headers"])

    def test_map_sample_payroll_with_fictional_template_and_period_bounds(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll_aliases.csv", period="2026-12")
        profile = load_mapping_profile(ROOT / "examples" / "sample_mapping_profile.json")
        template = ROOT / "examples" / "sample_target_template.csv"

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "mapped.csv"
            res = map_to_template_csv(report, profile, out, template_path=template)
            meta = serialize_mapping_result(res)

            self.assertTrue(meta["template_matched"])
            self.assertFalse(meta["dry_run"])
            self.assertEqual(meta["rows_processed"], 4)
            self.assertEqual(meta["blanked_zero_ee_count"], 1)  # FICT-103 (status N)
            self.assertEqual(meta["unmapped_target_columns"], ["Demo Manual Review Note"])

            serialized = json.dumps(meta)
            self.assertNotIn("FICT-101", serialized)
            self.assertNotIn("FICTIONAL_DEMO", serialized)

            with out.open("r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[0]["Demo Batch Note"], "FICTIONAL_DEMO")
            self.assertEqual(rows[0]["Demo Period Start"], "01/12/2026")
            self.assertEqual(rows[0]["Demo Period End"], "31/12/2026")
            self.assertEqual(rows[0]["Demo EEMC"], "0.00")
            self.assertEqual(rows[1]["Demo ERVC"], "500.00")
            self.assertEqual(rows[1]["Demo EEVC"], "500.00")
            # FICT-103: status N -> EEMC blanked
            self.assertEqual(rows[2]["Demo Record Type"], "NEW")
            self.assertEqual(rows[2]["Demo EEMC"], "")
            # FICT-104: status T -> Exit Date formatted DD/MM/YYYY
            self.assertEqual(rows[3]["Demo Record Type"], "TERMINATED")
            self.assertEqual(rows[3]["Demo Exit Date"], "20/12/2026")

    def test_preserve_preamble_rows_and_dry_run(self) -> None:
        report = validate_csv(ROOT / "examples" / "sample_payroll.csv", period="2026-12")
        with tempfile.TemporaryDirectory() as td:
            tpl = Path(td) / "preamble_tpl.csv"
            tpl.write_text(
                "Batch Header Line,Meta\n"
                "Ref,RI,EEMC\n",
                encoding="utf-8-sig",
            )
            profile = profile_from_dict(
                {
                    "profile_name": "preamble-test",
                    "header_row_index": 2,
                    "preserve_preamble_rows": True,
                    "amount_format": "comma",
                    "zero_ee_as_blank_below_min_income": True,
                    "field_map": {
                        "employee_ref": "Ref",
                        "relevant_income_hkd": "RI",
                        "effective_ee_mandatory_hkd": "EEMC",
                    },
                }
            )

            # Dry run writes nothing
            dry_out = Path(td) / "should_not_exist.csv"
            dry_res = map_to_template_csv(
                report, profile, dry_out, template_path=tpl, dry_run=True
            )
            self.assertTrue(dry_res.dry_run)
            self.assertIsNone(dry_res.output_path)
            self.assertFalse(dry_out.exists())
            self.assertEqual(dry_res.preamble_rows_preserved, 1)
            self.assertEqual(dry_res.blanked_zero_ee_count, 2)  # EMP-001 (<7100) + EMP-004 (N)

            # Real write preserves preamble row verbatim
            real_out = Path(td) / "real.csv"
            real_res = map_to_template_csv(report, profile, real_out, template_path=tpl)
            self.assertEqual(real_res.preamble_rows_preserved, 1)
            lines = real_out.read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual(lines[0], "Batch Header Line,Meta")
            self.assertEqual(lines[1], "Ref,RI,EEMC")
            self.assertEqual(lines[2], 'EMP-001,"6,500.00",')
            self.assertEqual(lines[4], 'EMP-003,"45,000.00","1,500.00"')

    def test_validate_mapping_profile_catches_all_errors(self) -> None:
        bad = profile_from_dict(
            {
                "profile_name": "bad",
                "amount_format": "scientific",
                "delimiter": ",,",
                "header_row_index": 0,
                "zero_ee_as_blank_for_statuses": ["Z"],
                "status_map": {"Q": "BAD"},
                "field_map": {
                    "nonexistent": "Col A",
                    "employee_ref": "Col A",
                    "status": "Missing Header",
                },
                "static_columns": {"Col A": "conflict"},
                "required_target_columns": ["Unmapped Req"],
            }
        )
        res = validate_mapping_profile(bad, template_headers=["Col A", "Col B"])
        self.assertFalse(res["ok"])
        codes = {e["code"] for e in res["errors"]}
        for expected in (
            "INVALID_AMOUNT_FORMAT",
            "INVALID_DELIMITER",
            "INVALID_HEADER_ROW",
            "INVALID_STATUS_RULE",
            "INVALID_STATUS_MAP_KEY",
            "UNKNOWN_SOURCE_FIELD",
            "DUPLICATE_TARGET_MAPPING",
            "TARGET_COLUMN_CONFLICT",
            "REQUIRED_COLUMN_UNMAPPED",
            "TARGET_HEADER_NOT_IN_TEMPLATE",
        ):
            self.assertIn(expected, codes)

    def test_refuses_export_when_validation_errors_exist(self) -> None:
        profile = load_mapping_profile(ROOT / "examples" / "sample_mapping_profile.json")
        with tempfile.TemporaryDirectory() as td:
            bad_csv = Path(td) / "bad.csv"
            bad_csv.write_text("employee_ref,status,relevant_income\nEMP-ERR,X,10000\n", encoding="utf-8")
            report = validate_csv(bad_csv, period="2026-12")
            out = Path(td) / "mapped.csv"
            with self.assertRaises(TemplateMappingError):
                map_to_template_csv(report, profile, out)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
