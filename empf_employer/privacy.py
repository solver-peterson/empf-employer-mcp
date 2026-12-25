"""Privacy boundary, allowlist anonymization, CSV formula checks, and safe atomic file I/O."""

from __future__ import annotations

import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .models import MappingResult, TemplateInspection, ValidationReport
from .rules import (
    STATUTORY_BASIS_AS_OF,
    get_staleness_warning,
    next_contribution_due_date,
    round_hkd,
)

# Characters that spreadsheet tools may interpret as executable formulas.
_FORMULA_PREFIXES = ("=", "+", "@", "\t", "\r")


def is_potential_csv_formula(value: str) -> bool:
    """Return True if a text identifier begins with characters that could trigger Excel formula execution."""
    if not value:
        return False
    return value[0] in _FORMULA_PREFIXES


def check_overwrite_protection(output_path: Path, protected_paths: Iterable[Path]) -> None:
    """Raise ValueError if output_path resolves to any protected input/config/template file."""
    resolved_out = output_path.expanduser().resolve()
    for path in protected_paths:
        if path is None:
            continue
        if resolved_out == path.expanduser().resolve():
            raise ValueError(f"Refusing to overwrite protected file: {path.name}")


def atomic_write_text(output_path: Path, content: str, *, encoding: str = "utf-8") -> Path:
    """Write text atomically via a temporary file in the target directory + os.replace."""
    resolved = output_path.expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".empf_tmp_", dir=str(resolved.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="") as fh:
            fh.write(content)
        os.replace(str(tmp_path), str(resolved))
    except Exception:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise
    return resolved


def serialize_validation_report(
    report: ValidationReport,
    *,
    anonymize: bool = True,
) -> Dict[str, Any]:
    """Serialize ValidationReport through an explicit allowlist.

    When anonymize=True (default):
      - NEVER includes employee_ref, names, HKIDs, or individual salaries/dates.
      - NEVER includes free-text row messages (only row number, severity, and machine code).
    """
    due_date: Optional[str] = None
    due_note: Optional[str] = None
    if report.period:
        due_date, due_note = next_contribution_due_date(report.period)

    issue_code_counts = dict(sorted(Counter(i.code for i in report.issues).items()))
    totals: Dict[str, str] = {
        "relevant_income": str(round_hkd(report.total_relevant_income)),
        "expected_employer_mandatory": str(round_hkd(report.total_expected_er)),
        "expected_employee_mandatory": str(round_hkd(report.total_expected_ee)),
        "expected_total_mandatory": str(round_hkd(report.total_expected_er + report.total_expected_ee)),
        "effective_employer_mandatory": str(round_hkd(report.total_effective_er)),
        "effective_employee_mandatory": str(round_hkd(report.total_effective_ee)),
        "effective_total_mandatory": str(round_hkd(report.total_effective_er + report.total_effective_ee)),
    }
    if report.total_er_voluntary > 0 or report.total_ee_voluntary > 0:
        totals["employer_voluntary"] = str(round_hkd(report.total_er_voluntary))
        totals["employee_voluntary"] = str(round_hkd(report.total_ee_voluntary))

    payload: Dict[str, Any] = {
        "ok": report.error_count == 0,
        "period": report.period,
        "contribution_due_hint": due_date,
        "contribution_due_note": due_note,
        "total_rows": report.total_rows,
        "valid_rows": report.valid_rows,
        "error_count": report.error_count,
        "warning_count": report.warning_count,
        "status_counts": dict(sorted(report.status_counts.items())),
        "resolved_columns": dict(sorted(report.resolved_headers.items())),
        "totals_hkd": totals,
        "issue_counts_by_code": issue_code_counts,
        "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
        "staleness_warning": get_staleness_warning(),
        "anonymized": anonymize,
    }

    if anonymize:
        payload["issues"] = [
            {"row": i.row_index, "severity": i.severity, "code": i.code}
            for i in report.issues
        ]
    else:
        payload["issues"] = [
            {
                "row": i.row_index,
                "severity": i.severity,
                "code": i.code,
                "message": i.message,
            }
            for i in report.issues
        ]

    return payload


def serialize_template_inspection(inspection: TemplateInspection) -> Dict[str, Any]:
    """Serialize header-only TemplateInspection safely (zero data-row content)."""
    return {
        "ok": True,
        "template_file": inspection.template_file,
        "encoding_used": inspection.encoding_used,
        "has_utf8_bom": inspection.has_utf8_bom,
        "delimiter": inspection.delimiter,
        "header_row_index": inspection.header_row_index,
        "preamble_row_count": inspection.preamble_row_count,
        "column_count": len(inspection.headers),
        "headers": [
            {"index": idx, "name": name}
            for idx, name in enumerate(inspection.headers, start=1)
        ],
        "duplicate_headers": list(inspection.duplicate_headers),
        "empty_header_indices": list(inspection.empty_header_indices),
        "privacy_note": "Header inspection only; no data rows were read or returned.",
    }


def serialize_mapping_result(result: MappingResult) -> Dict[str, Any]:
    """Serialize MappingResult strictly without employee PII or static_columns values."""
    payload: Dict[str, Any] = {
        "profile_name": result.profile_name,
        "template_version": result.template_version,
        "template_matched": result.template_matched,
        "dry_run": result.dry_run,
        "output_column_count": result.output_column_count,
        "mapped_column_count": result.mapped_column_count,
        "unmapped_target_columns": list(result.unmapped_target_columns),
        "blank_user_action_columns": list(result.blank_user_action_columns),
        "rows_processed": result.rows_processed,
        "blanked_zero_ee_count": result.blanked_zero_ee_count,
        "preamble_rows_preserved": result.preamble_rows_preserved,
        "encoding": result.encoding,
        "date_format": result.date_format,
        "amount_format": result.amount_format,
        "warnings": list(result.warnings),
    }
    if result.output_path is not None:
        payload["output_path"] = result.output_path
    return payload
