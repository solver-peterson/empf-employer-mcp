"""Extensible, zero-dependency CSV template inspector, profile drafter, and mapper.

Design principles:
  - Strictly separates open-source mapping mechanics from user-supplied official template headers.
  - NEVER guesses or hardcodes gated official eMPF column schemas.
  - Header inspection NEVER reads or returns any data row values.
  - Mapping summaries NEVER leak employee references, salaries, or static_columns values.
  - Atomic writes with overwrite protection and optional dry-run preview mode.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .models import (
    MappingResult,
    NormalizedRow,
    TemplateInspection,
    TemplateProfile,
    ValidationReport,
)
from .privacy import atomic_write_text
from .rules import MIN_RELEVANT_INCOME, VALID_STATUSES, period_bounds
from .validator import normalize_header_token

SUPPORTED_SOURCE_FIELDS = frozenset(
    {
        "period",
        "period_start_date",
        "period_end_date",
        "employee_ref",
        "status",
        "relevant_income_hkd",
        "expected_er_mandatory_hkd",
        "expected_ee_mandatory_hkd",
        "declared_er_mandatory_hkd",
        "declared_ee_mandatory_hkd",
        "effective_er_mandatory_hkd",
        "effective_ee_mandatory_hkd",
        "effective_total_mandatory_hkd",
        "er_voluntary_hkd",
        "ee_voluntary_hkd",
        "start_date",
        "termination_date",
    }
)

_EE_AMOUNT_FIELDS = frozenset(
    {
        "expected_ee_mandatory_hkd",
        "declared_ee_mandatory_hkd",
        "effective_ee_mandatory_hkd",
    }
)

_AMOUNT_FIELDS = frozenset(
    {
        "relevant_income_hkd",
        "expected_er_mandatory_hkd",
        "expected_ee_mandatory_hkd",
        "declared_er_mandatory_hkd",
        "declared_ee_mandatory_hkd",
        "effective_er_mandatory_hkd",
        "effective_ee_mandatory_hkd",
        "effective_total_mandatory_hkd",
        "er_voluntary_hkd",
        "ee_voluntary_hkd",
    }
)

_DATE_FIELDS = frozenset(
    {
        "period_start_date",
        "period_end_date",
        "start_date",
        "termination_date",
    }
)

_VALID_AMOUNT_FORMATS = frozenset({"plain", "comma"})

# Heuristic token keywords used ONLY by draft_mapping_profile() as human-reviewed suggestions.
_DRAFT_SUGGESTION_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("employee_ref", ("staff_no", "staff_id", "staff_ref", "employee_ref", "employee_id", "emp_no", "emp_id")),
    ("status", ("record_type", "instruction_type", "employee_status", "member_status", "status")),
    ("period_start_date", ("period_start", "contribution_period_start", "payroll_start")),
    ("period_end_date", ("period_end", "contribution_period_end", "payroll_end")),
    ("period", ("contribution_month", "contribution_period", "payroll_month", "period")),
    ("start_date", ("date_of_employment", "employment_date", "join_date", "hire_date", "start_date")),
    ("termination_date", ("termination_date", "last_working_day", "cessation_date", "exit_date")),
    ("relevant_income_hkd", ("relevant_income", "monthly_relevant_income")),
    ("effective_er_mandatory_hkd", ("ermc", "employer_mandatory", "er_mandatory")),
    ("effective_ee_mandatory_hkd", ("eemc", "employee_mandatory", "ee_mandatory")),
    ("er_voluntary_hkd", ("ervc", "employer_voluntary", "er_voluntary")),
    ("ee_voluntary_hkd", ("eevc", "employee_voluntary", "ee_voluntary")),
)


class TemplateMappingError(ValueError):
    """Raised when a mapping profile or template fails validation."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.details = details or {}


def profile_from_dict(data: Dict[str, Any]) -> TemplateProfile:
    """Parse and type-check a mapping profile dictionary into TemplateProfile."""
    if not isinstance(data, dict):
        raise TemplateMappingError("Mapping profile JSON must be an object")

    profile_name = str(data.get("profile_name", "")).strip()
    if not profile_name:
        raise TemplateMappingError("Mapping profile requires non-empty 'profile_name'")

    field_map_raw = data.get("field_map") or {}
    status_map_raw = data.get("status_map") or {}
    static_cols_raw = data.get("static_columns") or {}
    if not isinstance(field_map_raw, dict):
        raise TemplateMappingError("'field_map' must be a JSON object")
    if not isinstance(status_map_raw, dict):
        raise TemplateMappingError("'status_map' must be a JSON object")
    if not isinstance(static_cols_raw, dict):
        raise TemplateMappingError("'static_columns' must be a JSON object")

    zero_ee_statuses_raw = data.get("zero_ee_as_blank_for_statuses", ["N"])
    if not isinstance(zero_ee_statuses_raw, list):
        raise TemplateMappingError("'zero_ee_as_blank_for_statuses' must be a list")

    required_cols_raw = data.get("required_target_columns") or []
    blank_user_cols_raw = data.get("blank_fields_required_from_user") or []
    notes_raw = data.get("notes") or []
    if not isinstance(required_cols_raw, list) or not isinstance(blank_user_cols_raw, list):
        raise TemplateMappingError(
            "'required_target_columns' and 'blank_fields_required_from_user' must be lists"
        )
    if not isinstance(notes_raw, list):
        raise TemplateMappingError("'notes' must be a list")

    header_row_raw = data.get("header_row_index", 1)
    if not isinstance(header_row_raw, int) or isinstance(header_row_raw, bool):
        raise TemplateMappingError("'header_row_index' must be an integer >= 1")

    return TemplateProfile(
        profile_name=profile_name,
        template_version=str(data.get("template_version", "custom")).strip() or "custom",
        description=str(data.get("description", "")).strip(),
        encoding=str(data.get("encoding", "utf-8-sig")).strip() or "utf-8-sig",
        delimiter=str(data.get("delimiter", ",")),
        header_row_index=header_row_raw,
        preserve_preamble_rows=bool(data.get("preserve_preamble_rows", False)),
        date_format=str(data.get("date_format", "%Y-%m-%d")),
        amount_format=str(data.get("amount_format", "plain")).strip(),
        zero_ee_as_blank_for_statuses=tuple(
            str(s).strip().upper() for s in zero_ee_statuses_raw if str(s).strip()
        ),
        zero_ee_as_blank_below_min_income=bool(
            data.get("zero_ee_as_blank_below_min_income", False)
        ),
        field_map={str(k).strip(): str(v).strip() for k, v in field_map_raw.items()},
        status_map={str(k).strip().upper(): str(v) for k, v in status_map_raw.items()},
        static_columns={str(k).strip(): str(v) for k, v in static_cols_raw.items()},
        required_target_columns=tuple(str(c).strip() for c in required_cols_raw if str(c).strip()),
        blank_fields_required_from_user=tuple(
            str(c).strip() for c in blank_user_cols_raw if str(c).strip()
        ),
        notes=tuple(str(n) for n in notes_raw),
    )


def profile_to_dict(profile: TemplateProfile) -> Dict[str, Any]:
    """Serialize a TemplateProfile into JSON-compatible dictionary form."""
    return {
        "profile_name": profile.profile_name,
        "template_version": profile.template_version,
        "description": profile.description,
        "encoding": profile.encoding,
        "delimiter": profile.delimiter,
        "header_row_index": profile.header_row_index,
        "preserve_preamble_rows": profile.preserve_preamble_rows,
        "date_format": profile.date_format,
        "amount_format": profile.amount_format,
        "zero_ee_as_blank_for_statuses": list(profile.zero_ee_as_blank_for_statuses),
        "zero_ee_as_blank_below_min_income": profile.zero_ee_as_blank_below_min_income,
        "field_map": dict(profile.field_map),
        "status_map": dict(profile.status_map),
        "static_columns": dict(profile.static_columns),
        "required_target_columns": list(profile.required_target_columns),
        "blank_fields_required_from_user": list(profile.blank_fields_required_from_user),
        "notes": list(profile.notes),
    }


def load_mapping_profile(profile_path: Path) -> TemplateProfile:
    """Load a TemplateProfile from a local JSON file."""
    resolved = profile_path.expanduser().resolve()
    with resolved.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return profile_from_dict(data)


def _read_template_preamble_and_header(
    template_path: Path,
    *,
    encoding: str = "utf-8-sig",
    delimiter: str = ",",
    header_row_index: int = 1,
) -> Tuple[bool, List[List[str]], List[str]]:
    """Read ONLY preamble rows (1..header_row_index-1) and header row (header_row_index).

    Explicitly stops immediately at header_row_index so data rows are NEVER read.
    """
    if header_row_index < 1:
        raise ValueError("header_row_index must be >= 1")
    if len(delimiter) != 1:
        raise ValueError("delimiter must be a single character")

    resolved = template_path.expanduser().resolve()
    with resolved.open("rb") as raw_fh:
        has_utf8_bom = raw_fh.read(3) == b"\xef\xbb\xbf"

    preamble_rows: List[List[str]] = []
    header_row: Optional[List[str]] = None

    with resolved.open("r", encoding=encoding, newline="") as fh:
        reader = csv.reader(fh, delimiter=delimiter)
        for idx, row in enumerate(reader, start=1):
            if idx < header_row_index:
                preamble_rows.append(row)
                continue
            if idx == header_row_index:
                header_row = [cell.strip() for cell in row]
                break

    if header_row is None or len(header_row) == 0:
        raise ValueError(f"Header row {header_row_index} not found or empty in template CSV")

    return has_utf8_bom, preamble_rows, header_row


def inspect_csv_template(
    template_path: Path,
    *,
    encoding: str = "utf-8-sig",
    delimiter: str = ",",
    header_row_index: int = 1,
) -> TemplateInspection:
    """Inspect ONLY the header row of a blank CSV template (zero data-row reads)."""
    resolved = template_path.expanduser().resolve()
    has_bom, preamble_rows, raw_headers = _read_template_preamble_and_header(
        resolved,
        encoding=encoding,
        delimiter=delimiter,
        header_row_index=header_row_index,
    )

    seen: Dict[str, int] = {}
    duplicates: List[str] = []
    empty_indices: List[int] = []
    for col_idx, name in enumerate(raw_headers, start=1):
        if name == "":
            empty_indices.append(col_idx)
            continue
        seen[name] = seen.get(name, 0) + 1
        if seen[name] == 2:
            duplicates.append(name)

    return TemplateInspection(
        template_file=resolved.name,
        encoding_used=encoding,
        has_utf8_bom=has_bom,
        delimiter=delimiter,
        header_row_index=header_row_index,
        headers=tuple(raw_headers),
        duplicate_headers=tuple(duplicates),
        empty_header_indices=tuple(empty_indices),
        preamble_row_count=len(preamble_rows),
    )


def draft_mapping_profile(
    template_path: Path,
    *,
    profile_name: str = "local-custom-template",
    template_version: str = "custom",
    encoding: str = "utf-8-sig",
    delimiter: str = ",",
    header_row_index: int = 1,
) -> Dict[str, Any]:
    """Generate a human-reviewable mapping profile JSON draft from a local blank CSV template.

    Uses conservative header-token heuristics only; every suggestion MUST be verified
    against the official template instructions before production use.
    """
    inspection = inspect_csv_template(
        template_path,
        encoding=encoding,
        delimiter=delimiter,
        header_row_index=header_row_index,
    )

    suggested_map: Dict[str, str] = {}
    used_targets = set()
    for header in inspection.headers:
        if not header or header in used_targets:
            continue
        token = normalize_header_token(header)
        for source_field, keywords in _DRAFT_SUGGESTION_KEYWORDS:
            if source_field in suggested_map:
                continue
            if any(kw == token or kw in token for kw in keywords):
                suggested_map[source_field] = header
                used_targets.add(header)
                break

    unmapped = [h for h in inspection.headers if h and h not in used_targets]
    profile = TemplateProfile(
        profile_name=profile_name.strip() or "local-custom-template",
        template_version=template_version.strip() or "custom",
        description=(
            "Auto-drafted local mapping profile. Review every field mapping, date format, "
            "status code, and contribution-holiday blank rule against your downloaded template "
            "before production use. Keep outside public Git repositories."
        ),
        encoding="utf-8-sig" if inspection.has_utf8_bom else encoding,
        delimiter=delimiter,
        header_row_index=header_row_index,
        preserve_preamble_rows=inspection.preamble_row_count > 0,
        date_format="%Y-%m-%d",
        amount_format="plain",
        zero_ee_as_blank_for_statuses=("N",),
        zero_ee_as_blank_below_min_income=False,
        field_map=suggested_map,
        status_map={"N": "N", "E": "E", "T": "T"},
        static_columns={},
        required_target_columns=tuple(suggested_map.values()),
        blank_fields_required_from_user=tuple(unmapped),
        notes=(
            "Review all suggested mappings against the official template instructions.",
            "Do NOT commit profiles containing real employer account IDs to Git.",
        ),
    )

    return {
        "ok": True,
        "template_file": inspection.template_file,
        "column_count": len(inspection.headers),
        "suggested_count": len(suggested_map),
        "unmapped_headers": unmapped,
        "duplicate_headers": list(inspection.duplicate_headers),
        "empty_header_indices": list(inspection.empty_header_indices),
        "profile_draft": profile_to_dict(profile),
        "privacy_note": "Draft generated from header row only; no data rows were read.",
    }


def validate_mapping_profile(
    profile: TemplateProfile,
    template_headers: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Validate mapping profile definitions and optional alignment with template headers."""
    errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []

    if profile.header_row_index < 1:
        errors.append({"code": "INVALID_HEADER_ROW", "message": "header_row_index must be >= 1"})
    if len(profile.delimiter) != 1:
        errors.append({"code": "INVALID_DELIMITER", "message": "delimiter must be a single character"})
    if profile.amount_format not in _VALID_AMOUNT_FORMATS:
        errors.append(
            {
                "code": "INVALID_AMOUNT_FORMAT",
                "message": f"amount_format must be one of {sorted(_VALID_AMOUNT_FORMATS)}",
            }
        )

    try:
        sample_date = date(2026, 12, 31).strftime(profile.date_format)
        if not sample_date:
            raise ValueError("empty formatted date")
    except Exception:
        errors.append({"code": "INVALID_DATE_FORMAT", "message": "date_format is invalid"})

    for status_code in profile.zero_ee_as_blank_for_statuses:
        if status_code not in VALID_STATUSES:
            errors.append(
                {
                    "code": "INVALID_STATUS_RULE",
                    "message": f"Unknown status '{status_code}' in zero_ee_as_blank_for_statuses",
                }
            )

    for status_code in profile.status_map:
        if status_code not in VALID_STATUSES:
            errors.append(
                {
                    "code": "INVALID_STATUS_MAP_KEY",
                    "message": f"Unknown status '{status_code}' in status_map",
                }
            )

    mapped_targets_seen: Dict[str, str] = {}
    for src, tgt in profile.field_map.items():
        if src not in SUPPORTED_SOURCE_FIELDS:
            errors.append(
                {
                    "code": "UNKNOWN_SOURCE_FIELD",
                    "message": f"Unsupported source field: '{src}'",
                }
            )
        if not tgt:
            errors.append(
                {
                    "code": "EMPTY_TARGET_HEADER",
                    "message": f"Empty target header for source field '{src}'",
                }
            )
            continue
        if tgt in mapped_targets_seen:
            errors.append(
                {
                    "code": "DUPLICATE_TARGET_MAPPING",
                    "message": f"Target column '{tgt}' is mapped more than once",
                }
            )
        else:
            mapped_targets_seen[tgt] = src

    for tgt in profile.static_columns:
        if not tgt:
            errors.append(
                {
                    "code": "EMPTY_STATIC_TARGET_HEADER",
                    "message": "Empty target header in static_columns",
                }
            )
        elif tgt in mapped_targets_seen:
            errors.append(
                {
                    "code": "TARGET_COLUMN_CONFLICT",
                    "message": f"Target column '{tgt}' is defined in both field_map and static_columns",
                }
            )

    covered_targets = set(mapped_targets_seen.keys()) | {t for t in profile.static_columns if t}
    if not covered_targets:
        warnings.append(
            {
                "code": "EMPTY_MAPPING",
                "message": "No columns are mapped in field_map or static_columns",
            }
        )

    for req_col in profile.required_target_columns:
        if req_col not in covered_targets:
            errors.append(
                {
                    "code": "REQUIRED_COLUMN_UNMAPPED",
                    "message": f"Required target column '{req_col}' is not mapped",
                }
            )

    unmapped_target_columns: List[str] = []
    if template_headers is not None:
        non_empty_headers = [h for h in template_headers if h != ""]
        if len(non_empty_headers) != len(template_headers) or len(set(non_empty_headers)) != len(non_empty_headers):
            errors.append(
                {
                    "code": "DUPLICATE_OR_EMPTY_TEMPLATE_HEADERS",
                    "message": "Target template contains duplicate or empty column headers",
                }
            )

        header_set = set(non_empty_headers)
        referenced = (
            set(mapped_targets_seen.keys())
            | {t for t in profile.static_columns if t}
            | set(profile.required_target_columns)
            | set(profile.blank_fields_required_from_user)
        )
        for col in sorted(referenced - header_set):
            errors.append(
                {
                    "code": "TARGET_HEADER_NOT_IN_TEMPLATE",
                    "message": f"Target column '{col}' does not exist in target template headers",
                }
            )

        unmapped_target_columns = [h for h in non_empty_headers if h not in covered_targets]
        if unmapped_target_columns:
            warnings.append(
                {
                    "code": "UNMAPPED_TEMPLATE_COLUMNS",
                    "message": (
                        f"{len(unmapped_target_columns)} template column(s) left blank "
                        "because they are not mapped in profile."
                    ),
                }
            )

    blank_user_cols = list(profile.blank_fields_required_from_user)
    if blank_user_cols:
        warnings.append(
            {
                "code": "USER_ACTION_COLUMNS_BLANK",
                "message": (
                    f"{len(blank_user_cols)} column(s) require manual completion "
                    "before uploading to the official portal."
                ),
            }
        )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "mapped_target_columns": sorted(covered_targets),
        "unmapped_target_columns": unmapped_target_columns,
        "blank_user_action_columns": blank_user_cols,
    }


def _resolve_output_headers(
    profile: TemplateProfile,
    template_headers: Optional[Sequence[str]],
) -> List[str]:
    if template_headers is not None:
        return list(template_headers)
    headers: List[str] = []
    seen = set()
    for col in (
        list(profile.field_map.values())
        + list(profile.static_columns.keys())
        + list(profile.blank_fields_required_from_user)
    ):
        if col and col not in seen:
            headers.append(col)
            seen.add(col)
    return headers


def _format_amount(value: Optional[Decimal], amount_format: str) -> str:
    if value is None:
        return ""
    if amount_format == "comma":
        return f"{value:,.2f}"
    return f"{value:.2f}"


def _format_date(value: Optional[date], date_format: str) -> str:
    if value is None:
        return ""
    return value.strftime(date_format)


def _extract_source_value(
    row: NormalizedRow,
    period: Optional[str],
    period_start: Optional[date],
    period_end: Optional[date],
    source_field: str,
) -> Any:
    if source_field == "period":
        return period or ""
    if source_field == "period_start_date":
        return period_start
    if source_field == "period_end_date":
        return period_end
    if source_field == "employee_ref":
        return row.employee_ref
    if source_field == "status":
        return row.status
    if source_field == "relevant_income_hkd":
        return row.relevant_income
    if source_field == "expected_er_mandatory_hkd":
        return row.expected_er
    if source_field == "expected_ee_mandatory_hkd":
        return row.expected_ee
    if source_field == "declared_er_mandatory_hkd":
        return row.declared_er
    if source_field == "declared_ee_mandatory_hkd":
        return row.declared_ee
    if source_field == "effective_er_mandatory_hkd":
        return row.effective_er
    if source_field == "effective_ee_mandatory_hkd":
        return row.effective_ee
    if source_field == "effective_total_mandatory_hkd":
        return row.effective_er + row.effective_ee
    if source_field == "er_voluntary_hkd":
        return row.er_voluntary
    if source_field == "ee_voluntary_hkd":
        return row.ee_voluntary
    if source_field == "start_date":
        return row.start_date
    if source_field == "termination_date":
        return row.termination_date
    raise TemplateMappingError(f"Unsupported source field: '{source_field}'")


def map_to_template_csv(
    report: ValidationReport,
    profile: TemplateProfile,
    output_path: Optional[Path] = None,
    *,
    template_path: Optional[Path] = None,
    dry_run: bool = False,
) -> MappingResult:
    """Map validated payroll rows into a target CSV template layout (atomically unless dry_run=True)."""
    if report.error_count > 0:
        raise TemplateMappingError(
            "Validation errors present; refusing to export mapped template CSV"
        )
    if not dry_run and output_path is None:
        raise TemplateMappingError("output_path is required when dry_run is False")

    template_headers: Optional[List[str]] = None
    preamble_rows: List[List[str]] = []
    if template_path is not None:
        _, preamble_rows, template_headers = _read_template_preamble_and_header(
            template_path,
            encoding=profile.encoding,
            delimiter=profile.delimiter,
            header_row_index=profile.header_row_index,
        )

    validation = validate_mapping_profile(profile, template_headers=template_headers)
    if not validation["ok"]:
        raise TemplateMappingError("Mapping profile validation failed", details=validation)

    output_headers = _resolve_output_headers(profile, template_headers)
    p_start: Optional[date] = None
    p_end: Optional[date] = None
    if report.period:
        p_start, p_end = period_bounds(report.period)

    blanked_zero_ee_count = 0
    buf = io.StringIO()
    raw_writer = csv.writer(buf, delimiter=profile.delimiter, lineterminator="\n")

    preserved_preamble = 0
    if profile.preserve_preamble_rows and preamble_rows:
        for pre_row in preamble_rows:
            raw_writer.writerow(pre_row)
            preserved_preamble += 1

    writer = csv.DictWriter(
        buf,
        fieldnames=output_headers,
        delimiter=profile.delimiter,
        extrasaction="ignore",
        lineterminator="\n",
    )
    writer.writeheader()

    for row in report.normalized_rows:
        out_row: Dict[str, str] = {col: "" for col in output_headers}

        # Static columns stay strictly out of anonymized summaries
        for tgt, literal in profile.static_columns.items():
            if tgt in out_row:
                out_row[tgt] = literal

        for src, tgt in profile.field_map.items():
            value = _extract_source_value(row, report.period, p_start, p_end, src)
            if src == "status":
                out_row[tgt] = profile.status_map.get(str(value), str(value))
            elif src in _DATE_FIELDS:
                out_row[tgt] = _format_date(value, profile.date_format)
            elif src in _AMOUNT_FIELDS:
                dec_val: Optional[Decimal] = value
                if (
                    src in _EE_AMOUNT_FIELDS
                    and dec_val == Decimal("0.00")
                    and (
                        row.status in profile.zero_ee_as_blank_for_statuses
                        or (
                            profile.zero_ee_as_blank_below_min_income
                            and row.relevant_income < MIN_RELEVANT_INCOME
                        )
                    )
                ):
                    out_row[tgt] = ""
                    blanked_zero_ee_count += 1
                else:
                    out_row[tgt] = _format_amount(dec_val, profile.amount_format)
            else:
                out_row[tgt] = "" if value is None else str(value)

        writer.writerow(out_row)

    written_path: Optional[str] = None
    if not dry_run and output_path is not None:
        resolved = atomic_write_text(output_path, buf.getvalue(), encoding=profile.encoding)
        written_path = str(resolved)

    return MappingResult(
        profile_name=profile.profile_name,
        template_version=profile.template_version,
        template_matched=template_path is not None,
        dry_run=dry_run,
        output_path=written_path,
        output_column_count=len(output_headers),
        mapped_column_count=len(validation["mapped_target_columns"]),
        unmapped_target_columns=tuple(validation["unmapped_target_columns"]),
        blank_user_action_columns=tuple(validation["blank_user_action_columns"]),
        rows_processed=len(report.normalized_rows),
        blanked_zero_ee_count=blanked_zero_ee_count,
        preamble_rows_preserved=preserved_preamble,
        encoding=profile.encoding,
        date_format=profile.date_format,
        amount_format=profile.amount_format,
        warnings=tuple(validation["warnings"]),
    )
