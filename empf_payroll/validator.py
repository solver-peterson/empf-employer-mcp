"""Local-first payroll CSV validator with flexible header aliases and normalized export."""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .models import NormalizedRow, ValidationIssue, ValidationReport
from .privacy import atomic_write_text, is_potential_csv_formula
from .rules import (
    VALID_STATUSES,
    calculate_monthly_mandatory,
    evaluate_new_hire_holiday,
    parse_hkd,
    parse_iso_date,
    parse_period,
    period_bounds,
)

# Canonical internal column -> normalized lowercase alias tokens.
HEADER_ALIASES: Dict[str, Tuple[str, ...]] = {
    "employee_ref": (
        "employee_ref",
        "employeeref",
        "employee_id",
        "employeeid",
        "staff_id",
        "staffid",
        "staff_no",
        "staffno",
        "emp_id",
        "empid",
        "emp_no",
        "empno",
        "member_ref",
    ),
    "status": (
        "status",
        "employee_status",
        "employeestatus",
        "record_type",
        "recordtype",
        "instruction_type",
        "instructiontype",
        "member_status",
    ),
    "relevant_income": (
        "relevant_income",
        "relevantincome",
        "relevant_income_hkd",
        "relevantincomehkd",
        "ri",
        "monthly_relevant_income",
    ),
    "er_mandatory": (
        "er_mandatory",
        "ermandatory",
        "er_mandatory_hkd",
        "ermc",
        "employer_mandatory",
        "employer_mandatory_contribution",
        "declared_er_mandatory_hkd",
    ),
    "ee_mandatory": (
        "ee_mandatory",
        "eemandatory",
        "ee_mandatory_hkd",
        "eemc",
        "employee_mandatory",
        "employee_mandatory_contribution",
        "declared_ee_mandatory_hkd",
    ),
    "er_voluntary": (
        "er_voluntary",
        "ervoluntary",
        "er_voluntary_hkd",
        "ervc",
        "employer_voluntary",
        "employer_voluntary_contribution",
    ),
    "ee_voluntary": (
        "ee_voluntary",
        "eevoluntary",
        "ee_voluntary_hkd",
        "eevc",
        "employee_voluntary",
        "employee_voluntary_contribution",
    ),
    "start_date": (
        "start_date",
        "startdate",
        "date_of_employment",
        "employment_date",
        "join_date",
        "joindate",
        "hire_date",
        "commencement_date",
    ),
    "termination_date": (
        "termination_date",
        "terminationdate",
        "last_working_day",
        "last_day_of_employment",
        "date_of_termination",
        "cessation_date",
        "exit_date",
    ),
}

STATUS_ALIASES: Dict[str, str] = {
    "N": "N",
    "NEW": "N",
    "ENROL": "N",
    "ENROLMENT": "N",
    "E": "E",
    "EXISTING": "E",
    "ACTIVE": "E",
    "T": "T",
    "TERM": "T",
    "TERMINATED": "T",
    "TERMINATION": "T",
}

REQUIRED_CANONICAL_COLUMNS = ("employee_ref", "status", "relevant_income")
_NORMALIZE_RE = re.compile(r"[^a-z0-9]+")


def normalize_header_token(header: str) -> str:
    """Normalize a CSV header into a lowercase snake_case lookup token."""
    cleaned = (header or "").strip().lower()
    cleaned = cleaned.replace("(hkd)", "").replace("hk$", "")
    return _NORMALIZE_RE.sub("_", cleaned).strip("_")


def resolve_input_headers(fieldnames: List[str]) -> Tuple[Dict[str, str], List[str]]:
    """Map raw CSV headers to canonical field names via case-insensitive aliases.

    Returns (canonical_to_raw_header, duplicate_canonical_fields).
    """
    alias_lookup: Dict[str, str] = {}
    for canonical, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            alias_lookup[normalize_header_token(alias)] = canonical

    resolved: Dict[str, str] = {}
    duplicates: List[str] = []
    for raw_name in fieldnames:
        if not raw_name:
            continue
        token = normalize_header_token(raw_name)
        canonical = alias_lookup.get(token)
        if canonical is None:
            continue
        if canonical in resolved:
            if canonical not in duplicates:
                duplicates.append(canonical)
        else:
            resolved[canonical] = raw_name
    return resolved, duplicates


def _resolve_status(raw: str) -> Optional[str]:
    token = (raw or "").strip().upper()
    if token in VALID_STATUSES:
        return token
    return STATUS_ALIASES.get(token)


def validate_csv(input_path: Path, *, period: Optional[str] = None) -> ValidationReport:
    """Validate a local monthly payroll CSV against HK MPF statutory rules."""
    period_start = None
    period_end = None
    if period is not None:
        parse_period(period)
        period_start, period_end = period_bounds(period)

    resolved_path = input_path.expanduser().resolve()
    report = ValidationReport(period=period)

    with resolved_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError("Input CSV has no header row")

        resolved_headers, dup_canonicals = resolve_input_headers(list(reader.fieldnames))
        if dup_canonicals:
            raise ValueError(
                f"Ambiguous duplicate columns mapped to canonical field(s): {sorted(dup_canonicals)}"
            )

        missing = [c for c in REQUIRED_CANONICAL_COLUMNS if c not in resolved_headers]
        if missing:
            raise ValueError(f"Missing required CSV columns: {sorted(missing)}")

        report.resolved_headers = dict(resolved_headers)

        seen_refs: Counter = Counter()
        for idx, raw_row in enumerate(reader, start=2):  # 1-indexed CSV line (1 = header)
            # Skip completely blank trailing rows safely
            if all((v or "").strip() == "" for v in raw_row.values()):
                continue

            report.total_rows += 1

            def _get(canonical: str) -> str:
                raw_col = resolved_headers.get(canonical)
                if raw_col is None:
                    return ""
                return (raw_row.get(raw_col) or "").strip()

            ref = _get("employee_ref")
            status_raw = _get("status")
            income_raw = _get("relevant_income")
            er_raw = _get("er_mandatory")
            ee_raw = _get("ee_mandatory")
            ervc_raw = _get("er_voluntary")
            eevc_raw = _get("ee_voluntary")
            start_raw = _get("start_date")
            term_raw = _get("termination_date")

            row_has_error = False

            # 1. Employee ref checks
            if not ref:
                report.issues.append(
                    ValidationIssue(idx, "MISSING_EMPLOYEE_REF", "error", "employee_ref is empty")
                )
                row_has_error = True
            else:
                if is_potential_csv_formula(ref):
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "POTENTIAL_CSV_FORMULA",
                            "warning",
                            "employee_ref starts with a spreadsheet formula character (=, +, @, tab)",
                        )
                    )
                seen_refs[ref] += 1
                if seen_refs[ref] > 1:
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "DUPLICATE_EMPLOYEE_REF",
                            "error",
                            "Duplicate employee_ref detected in payroll CSV",
                        )
                    )
                    row_has_error = True

            # 2. Status check
            status = _resolve_status(status_raw)
            if status is None:
                report.issues.append(
                    ValidationIssue(idx, "INVALID_STATUS", "error", "status must be one of N/E/T")
                )
                row_has_error = True
            else:
                report.status_counts[status] += 1

            # 3. Relevant income check
            income = parse_hkd(income_raw)
            if income is None or income < Decimal("0.00"):
                report.issues.append(
                    ValidationIssue(
                        idx,
                        "INVALID_RELEVANT_INCOME",
                        "error",
                        "relevant_income must be a non-negative HKD decimal",
                    )
                )
                row_has_error = True

            # 4. Strict calendar date checks
            start_dt = None
            if start_raw:
                start_dt = parse_iso_date(start_raw)
                if start_dt is None:
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "INVALID_START_DATE",
                            "error",
                            "start_date must be a valid YYYY-MM-DD calendar date",
                        )
                    )
                    row_has_error = True

            term_dt = None
            if term_raw:
                term_dt = parse_iso_date(term_raw)
                if term_dt is None:
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "INVALID_TERMINATION_DATE",
                            "error",
                            "termination_date must be a valid YYYY-MM-DD calendar date",
                        )
                    )
                    row_has_error = True

            if start_dt is not None and term_dt is not None and term_dt < start_dt:
                report.issues.append(
                    ValidationIssue(
                        idx,
                        "TERMINATION_BEFORE_START",
                        "error",
                        "termination_date cannot be earlier than start_date",
                    )
                )
                row_has_error = True

            if start_dt is not None and period_end is not None and start_dt > period_end:
                report.issues.append(
                    ValidationIssue(
                        idx,
                        "START_DATE_AFTER_PERIOD",
                        "warning",
                        "start_date falls after the end of the contribution period",
                    )
                )

            if term_dt is not None and period_start is not None and term_dt < period_start:
                report.issues.append(
                    ValidationIssue(
                        idx,
                        "TERMINATION_BEFORE_PERIOD",
                        "warning",
                        "termination_date is earlier than the start of the contribution period",
                    )
                )

            if status == "T" and not term_raw:
                report.issues.append(
                    ValidationIssue(
                        idx,
                        "TERMINATION_DATE_MISSING",
                        "warning",
                        "Status T should include termination_date",
                    )
                )

            # 5. Optional voluntary contributions
            er_voluntary = None
            if ervc_raw != "":
                er_voluntary = parse_hkd(ervc_raw)
                if er_voluntary is None or er_voluntary < Decimal("0.00"):
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "INVALID_ER_VOLUNTARY",
                            "error",
                            "er_voluntary must be a non-negative HKD decimal",
                        )
                    )
                    row_has_error = True

            ee_voluntary = None
            if eevc_raw != "":
                ee_voluntary = parse_hkd(eevc_raw)
                if ee_voluntary is None or ee_voluntary < Decimal("0.00"):
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "INVALID_EE_VOLUNTARY",
                            "error",
                            "ee_voluntary must be a non-negative HKD decimal",
                        )
                    )
                    row_has_error = True

            # 6. New-hire 30-day contribution holiday evaluation
            holiday_exempt_calendar: Optional[bool] = None
            if status == "N":
                if start_dt is not None and period is not None:
                    holiday_eval = evaluate_new_hire_holiday(start_dt, period=period)
                    holiday_exempt_calendar = holiday_eval.ee_exempt_for_calendar_period
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "NEW_HIRE_HOLIDAY_REVIEW",
                            "warning",
                            holiday_eval.note,
                        )
                    )
                else:
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "NEW_HIRE_HOLIDAY_REVIEW",
                            "warning",
                            "Status N: verify 30-day employee mandatory contribution holiday manually",
                        )
                    )

            if row_has_error or income is None or status is None:
                continue

            # 7. Statutory calculation & cross-check
            calc = calculate_monthly_mandatory(income)
            expected_er = calc.employer_mandatory
            expected_ee = calc.employee_mandatory

            declared_er: Optional[Decimal] = None
            if er_raw != "":
                declared_er = parse_hkd(er_raw)
                if declared_er is None or declared_er < Decimal("0.00"):
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "INVALID_DECLARED_ER",
                            "error",
                            "er_mandatory must be a non-negative HKD decimal",
                        )
                    )
                    row_has_error = True
                elif declared_er != expected_er:
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "ER_CONTRIBUTION_MISMATCH",
                            "error",
                            "Declared ERMC differs from statutory monthly calculation",
                        )
                    )
                    row_has_error = True

            declared_ee: Optional[Decimal] = None
            if ee_raw != "":
                declared_ee = parse_hkd(ee_raw)
                if declared_ee is None or declared_ee < Decimal("0.00"):
                    report.issues.append(
                        ValidationIssue(
                            idx,
                            "INVALID_DECLARED_EE",
                            "error",
                            "ee_mandatory must be a non-negative HKD decimal",
                        )
                    )
                    row_has_error = True
                elif declared_ee != expected_ee:
                    # For status N with declared EE == 0.00, check whether contribution holiday applies.
                    if status == "N" and declared_ee == Decimal("0.00"):
                        if holiday_exempt_calendar is False:
                            report.issues.append(
                                ValidationIssue(
                                    idx,
                                    "EE_CONTRIBUTION_MISMATCH",
                                    "error",
                                    "Declared EEMC is 0.00 after the calendar-month 30-day holiday window",
                                )
                            )
                            row_has_error = True
                        else:
                            report.issues.append(
                                ValidationIssue(
                                    idx,
                                    "NEW_HIRE_HOLIDAY_ZERO_EE",
                                    "warning",
                                    "Declared EEMC is 0.00 during potential new-hire 30-day contribution holiday",
                                )
                            )
                    else:
                        report.issues.append(
                            ValidationIssue(
                                idx,
                                "EE_CONTRIBUTION_MISMATCH",
                                "error",
                                "Declared EEMC differs from statutory monthly calculation",
                            )
                        )
                        row_has_error = True

            if row_has_error:
                continue

            norm_row = NormalizedRow(
                row_index=idx,
                employee_ref=ref,
                status=status,
                relevant_income=income,
                expected_er=expected_er,
                expected_ee=expected_ee,
                declared_er=declared_er,
                declared_ee=declared_ee,
                er_voluntary=er_voluntary,
                ee_voluntary=ee_voluntary,
                start_date=start_dt,
                termination_date=term_dt,
            )
            report.valid_rows += 1
            report.total_relevant_income += income
            report.total_expected_er += expected_er
            report.total_expected_ee += expected_ee
            report.total_effective_er += norm_row.effective_er
            report.total_effective_ee += norm_row.effective_ee
            if er_voluntary is not None:
                report.total_er_voluntary += er_voluntary
            if ee_voluntary is not None:
                report.total_ee_voluntary += ee_voluntary
            report.normalized_rows.append(norm_row)

    return report


NORMALIZED_FIELDNAMES: Tuple[str, ...] = (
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
    "er_voluntary_hkd",
    "ee_voluntary_hkd",
    "start_date",
    "termination_date",
)


def write_normalized_csv(report: ValidationReport, output_path: Path) -> Path:
    """Atomically write a verified intermediate CSV for local review or template mapping."""
    if report.error_count > 0:
        raise ValueError("Validation errors present; refusing to export normalized CSV")

    p_start = ""
    p_end = ""
    if report.period:
        start_d, end_d = period_bounds(report.period)
        p_start = start_d.isoformat()
        p_end = end_d.isoformat()

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(NORMALIZED_FIELDNAMES), lineterminator="\n")
    writer.writeheader()
    for row in report.normalized_rows:
        writer.writerow(
            {
                "period": report.period or "",
                "period_start_date": p_start,
                "period_end_date": p_end,
                "employee_ref": row.employee_ref,
                "status": row.status,
                "relevant_income_hkd": f"{row.relevant_income:.2f}",
                "expected_er_mandatory_hkd": f"{row.expected_er:.2f}",
                "expected_ee_mandatory_hkd": f"{row.expected_ee:.2f}",
                "declared_er_mandatory_hkd": "" if row.declared_er is None else f"{row.declared_er:.2f}",
                "declared_ee_mandatory_hkd": "" if row.declared_ee is None else f"{row.declared_ee:.2f}",
                "effective_er_mandatory_hkd": f"{row.effective_er:.2f}",
                "effective_ee_mandatory_hkd": f"{row.effective_ee:.2f}",
                "er_voluntary_hkd": "" if row.er_voluntary is None else f"{row.er_voluntary:.2f}",
                "ee_voluntary_hkd": "" if row.ee_voluntary is None else f"{row.ee_voluntary:.2f}",
                "start_date": "" if row.start_date is None else row.start_date.isoformat(),
                "termination_date": "" if row.termination_date is None else row.termination_date.isoformat(),
            }
        )

    return atomic_write_text(output_path, buf.getvalue(), encoding="utf-8")
