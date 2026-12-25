#!/usr/bin/env python3
"""
mpf_validator.py — Local-first, zero-dependency Hong Kong MPF payroll validator.

Designed for eMPF Employer Payroll MCP (open-source, privacy-first):
  - Runs 100% locally with Python 3.9+ stdlib (no network calls, no third-party deps).
  - Uses Decimal arithmetic with ROUND_HALF_UP (no float rounding bugs).
  - Supports --anonymize-summary so validation output contains ZERO employee PII
    (safe to share with AI assistants for troubleshooting).
  - Optional --emit-normalized exports a verified intermediate CSV for mapping into
    the latest official eMPF Simplified/Standardized Excel or CSV template.

Input CSV columns (flexible header aliases supported):
  - employee_ref        (opaque internal ID; never printed in anonymized mode)
  - status              (N = New, E = Existing, T = Terminated)
  - relevant_income     (monthly relevant income in HKD)
  - er_mandatory        (optional; employer mandatory contribution in CSV for cross-check)
  - ee_mandatory        (optional; employee mandatory contribution in CSV for cross-check)
  - start_date          (optional; YYYY-MM-DD)
  - termination_date    (optional; YYYY-MM-DD)
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MIN_RELEVANT_INCOME = Decimal("7100.00")
MAX_RELEVANT_INCOME = Decimal("30000.00")
STATUTORY_RATE = Decimal("0.05")
MAX_MANDATORY_CONTRIBUTION = Decimal("1500.00")
VALID_STATUSES = frozenset({"N", "E", "T"})
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def round_hkd(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_monthly_mandatory(relevant_income: Decimal) -> Tuple[Decimal, Decimal]:
    """Return (employer_mandatory, employee_mandatory) for monthly-paid regular staff.

    Does NOT automatically apply the new-hire 30-day employee contribution holiday;
    callers flag status == 'N' for human review instead of guessing incomplete periods.
    """
    if relevant_income < Decimal("0"):
        raise ValueError("relevant_income must be >= 0")
    er = min(round_hkd(relevant_income * STATUTORY_RATE), MAX_MANDATORY_CONTRIBUTION)
    if relevant_income < MIN_RELEVANT_INCOME:
        ee = Decimal("0.00")
    else:
        ee = min(round_hkd(relevant_income * STATUTORY_RATE), MAX_MANDATORY_CONTRIBUTION)
    return er, ee


def _parse_decimal(raw: str) -> Optional[Decimal]:
    cleaned = (raw or "").strip().replace(",", "").replace("$", "")
    if cleaned == "":
        return None
    try:
        return round_hkd(Decimal(cleaned))
    except InvalidOperation:
        return None


@dataclass
class Issue:
    row_index: int
    code: str
    severity: str  # "error" | "warning"
    message: str


@dataclass
class NormalizedRow:
    row_index: int
    employee_ref: str
    status: str
    relevant_income: Decimal
    expected_er: Decimal
    expected_ee: Decimal
    declared_er: Optional[Decimal]
    declared_ee: Optional[Decimal]
    start_date: str
    termination_date: str


@dataclass
class ValidationReport:
    period: Optional[str]
    total_rows: int = 0
    valid_rows: int = 0
    status_counts: Counter = field(default_factory=Counter)
    total_relevant_income: Decimal = Decimal("0.00")
    total_expected_er: Decimal = Decimal("0.00")
    total_expected_ee: Decimal = Decimal("0.00")
    issues: List[Issue] = field(default_factory=list)
    normalized_rows: List[NormalizedRow] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")

    def to_summary_dict(self, *, anonymize: bool = True) -> Dict[str, object]:
        issue_code_counts = dict(sorted(Counter(i.code for i in self.issues).items()))
        summary: Dict[str, object] = {
            "ok": self.error_count == 0,
            "period": self.period,
            "contribution_due_hint": _next_contribution_due(self.period) if self.period else None,
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "status_counts": dict(sorted(self.status_counts.items())),
            "totals_hkd": {
                "relevant_income": str(round_hkd(self.total_relevant_income)),
                "expected_employer_mandatory": str(round_hkd(self.total_expected_er)),
                "expected_employee_mandatory": str(round_hkd(self.total_expected_ee)),
                "expected_total_mandatory": str(
                    round_hkd(self.total_expected_er + self.total_expected_ee)
                ),
            },
            "issue_counts_by_code": issue_code_counts,
            "anonymized": anonymize,
        }
        if not anonymize:
            summary["issues"] = [
                {
                    "row": i.row_index,
                    "severity": i.severity,
                    "code": i.code,
                    "message": i.message,
                }
                for i in self.issues
            ]
        else:
            # Anonymized mode omits row-level details and never prints employee_ref/salaries.
            summary["issues"] = [
                {"row": i.row_index, "severity": i.severity, "code": i.code}
                for i in self.issues
            ]
        return summary


def _next_contribution_due(period: Optional[str]) -> Optional[str]:
    if not period or not PERIOD_RE.match(period):
        return None
    year_s, month_s = period.split("-")
    year, month = int(year_s), int(month_s)
    if month == 12:
        return f"{year + 1:04d}-01-10"
    return f"{year:04d}-{month + 1:02d}-10"


def validate_csv(input_path: Path, *, period: Optional[str] = None) -> ValidationReport:
    if period is not None and not PERIOD_RE.match(period):
        raise ValueError(f"Invalid --period '{period}' (expected YYYY-MM)")

    report = ValidationReport(period=period)
    with input_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError("Input CSV has no header row")

        required_cols = {"employee_ref", "status", "relevant_income"}
        present = {c.strip() for c in reader.fieldnames if c}
        missing = sorted(required_cols - present)
        if missing:
            raise ValueError(f"Missing required CSV columns: {missing}")

        seen_refs: Counter = Counter()
        for idx, raw_row in enumerate(reader, start=2):  # CSV line number (1 = header)
            report.total_rows += 1
            row = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k}
            ref = row.get("employee_ref", "")
            status = row.get("status", "").upper()
            income_raw = row.get("relevant_income", "")
            start_date = row.get("start_date", "")
            term_date = row.get("termination_date", "")

            row_has_error = False

            if not ref:
                report.issues.append(Issue(idx, "MISSING_EMPLOYEE_REF", "error", "employee_ref is empty"))
                row_has_error = True
            else:
                seen_refs[ref] += 1
                if seen_refs[ref] > 1:
                    report.issues.append(
                        Issue(idx, "DUPLICATE_EMPLOYEE_REF", "error", "Duplicate employee_ref in file")
                    )
                    row_has_error = True

            if status not in VALID_STATUSES:
                report.issues.append(
                    Issue(idx, "INVALID_STATUS", "error", f"status must be one of N/E/T")
                )
                row_has_error = True
            else:
                report.status_counts[status] += 1

            income = _parse_decimal(income_raw)
            if income is None or income < Decimal("0"):
                report.issues.append(
                    Issue(idx, "INVALID_RELEVANT_INCOME", "error", "relevant_income must be a non-negative number")
                )
                row_has_error = True

            if start_date and not DATE_RE.match(start_date):
                report.issues.append(
                    Issue(idx, "INVALID_START_DATE", "error", "start_date must be YYYY-MM-DD")
                )
                row_has_error = True

            if term_date and not DATE_RE.match(term_date):
                report.issues.append(
                    Issue(idx, "INVALID_TERMINATION_DATE", "error", "termination_date must be YYYY-MM-DD")
                )
                row_has_error = True

            if status == "T" and not term_date:
                report.issues.append(
                    Issue(idx, "TERMINATION_DATE_MISSING", "warning", "Status T should include termination_date")
                )

            if status == "N":
                report.issues.append(
                    Issue(
                        idx,
                        "NEW_HIRE_HOLIDAY_REVIEW",
                        "warning",
                        "Status N: verify 30-day employee mandatory contribution holiday manually",
                    )
                )

            if row_has_error or income is None:
                continue

            expected_er, expected_ee = calculate_monthly_mandatory(income)
            declared_er = _parse_decimal(row.get("er_mandatory", ""))
            declared_ee = _parse_decimal(row.get("ee_mandatory", ""))

            if row.get("er_mandatory", "") != "" and declared_er is None:
                report.issues.append(
                    Issue(idx, "INVALID_DECLARED_ER", "error", "er_mandatory is not a valid number")
                )
                row_has_error = True
            elif declared_er is not None and declared_er != expected_er:
                report.issues.append(
                    Issue(
                        idx,
                        "ER_CONTRIBUTION_MISMATCH",
                        "error",
                        "Declared ERMC differs from statutory monthly calculation",
                    )
                )
                row_has_error = True

            if row.get("ee_mandatory", "") != "" and declared_ee is None:
                report.issues.append(
                    Issue(idx, "INVALID_DECLARED_EE", "error", "ee_mandatory is not a valid number")
                )
                row_has_error = True
            elif declared_ee is not None and declared_ee != expected_ee:
                # For status N, mismatch may reflect the legal 30-day holiday -> warning instead of hard error.
                sev = "warning" if status == "N" and declared_ee == Decimal("0.00") else "error"
                code = "NEW_HIRE_HOLIDAY_ZERO_EE" if sev == "warning" else "EE_CONTRIBUTION_MISMATCH"
                report.issues.append(
                    Issue(idx, code, sev, "Declared EEMC differs from standard monthly calculation")
                )
                if sev == "error":
                    row_has_error = True

            if not row_has_error:
                report.valid_rows += 1
                report.total_relevant_income += income
                report.total_expected_er += expected_er
                report.total_expected_ee += expected_ee
                report.normalized_rows.append(
                    NormalizedRow(
                        row_index=idx,
                        employee_ref=ref,
                        status=status,
                        relevant_income=income,
                        expected_er=expected_er,
                        expected_ee=expected_ee,
                        declared_er=declared_er,
                        declared_ee=declared_ee,
                        start_date=start_date,
                        termination_date=term_date,
                    )
                )

    return report


def write_normalized_csv(report: ValidationReport, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "period",
        "employee_ref",
        "status",
        "relevant_income_hkd",
        "expected_er_mandatory_hkd",
        "expected_ee_mandatory_hkd",
        "declared_er_mandatory_hkd",
        "declared_ee_mandatory_hkd",
        "start_date",
        "termination_date",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in report.normalized_rows:
            writer.writerow(
                {
                    "period": report.period or "",
                    "employee_ref": r.employee_ref,
                    "status": r.status,
                    "relevant_income_hkd": f"{r.relevant_income:.2f}",
                    "expected_er_mandatory_hkd": f"{r.expected_er:.2f}",
                    "expected_ee_mandatory_hkd": f"{r.expected_ee:.2f}",
                    "declared_er_mandatory_hkd": "" if r.declared_er is None else f"{r.declared_er:.2f}",
                    "declared_ee_mandatory_hkd": "" if r.declared_ee is None else f"{r.declared_ee:.2f}",
                    "start_date": r.start_date,
                    "termination_date": r.termination_date,
                }
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Local-first Hong Kong MPF payroll validator.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate a monthly payroll CSV locally.")
    p_val.add_argument("--input", required=True, help="Path to local payroll CSV.")
    p_val.add_argument("--period", help="Contribution period in YYYY-MM format.")
    p_val.add_argument(
        "--anonymize-summary",
        action="store_true",
        help="Omit employee references and row-level free-text messages (safe for AI chats).",
    )
    p_val.add_argument(
        "--emit-normalized",
        help="Optional path to write a verified intermediate CSV (never overwrites input).",
    )

    args = parser.parse_args()
    in_path = Path(args.input).expanduser().resolve()
    if args.emit_normalized:
        out_path = Path(args.emit_normalized).expanduser().resolve()
        if out_path == in_path:
            print(json.dumps({"ok": False, "error": "Refusing to overwrite input CSV"}))
            return 2

    try:
        report = validate_csv(in_path, period=args.period)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2

    if args.emit_normalized and report.error_count == 0:
        write_normalized_csv(report, Path(args.emit_normalized).expanduser().resolve())

    print(
        json.dumps(
            report.to_summary_dict(anonymize=args.anonymize_summary),
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report.error_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
