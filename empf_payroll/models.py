"""Domain data models for eMPF Employer MCP (`empf-employer-mcp`)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class HolidayEvaluation:
    """Calendar-month evaluation of the HK MPF 30-day new-hire employee contribution holiday."""

    start_date: date
    day_30_date: date
    first_calendar_ee_period: str
    period: Optional[str]
    ee_exempt_for_calendar_period: Optional[bool]
    note: str


@dataclass(frozen=True)
class ContributionResult:
    """Deterministic HK MPF statutory mandatory contribution result across supported regimes."""

    relevant_income: Decimal
    employer_mandatory: Decimal
    employee_mandatory: Decimal
    band: str
    regime: str = "regular_monthly"
    holiday: Optional[HolidayEvaluation] = None
    notes: Tuple[str, ...] = ()
    official_sources: Tuple[str, ...] = ()
    statutory_basis_as_of: str = ""

    @property
    def total_mandatory(self) -> Decimal:
        return self.employer_mandatory + self.employee_mandatory


@dataclass(frozen=True)
class EnrolmentEvaluation:
    """Deterministic evaluation of new-hire MPF eligibility, 60-day deadline, and regime routing."""

    supported: bool
    enrolment_required: Optional[bool]
    recommended_regime: str
    scheme_type: str
    employee_category: str
    start_date: date
    enrolment_deadline: Optional[date]
    days_until_deadline: Optional[int]
    deadline_status: str  # "not_applicable" | "on_track" | "due_soon" | "overdue" | "day_1_required"
    holiday: Optional[HolidayEvaluation]
    reasons: Tuple[str, ...]
    checklist: Tuple[str, ...]
    official_sources: Tuple[str, ...]
    statutory_basis_as_of: str


@dataclass(frozen=True)
class TerminationEvaluation:
    """Deterministic evaluation of employee termination reporting & 2025-05-01 offsetting transition."""

    supported: bool
    scheme_type: str
    employee_category: str
    start_date: date
    termination_date: date
    reporting_required_to_empf: bool
    reporting_deadline: Optional[str]
    reporting_deadline_note: Optional[str]
    offsetting_transition_status: str  # "pre_transition_only" | "split_pre_and_post_transition" | "post_transition_only_no_ermc_offset" | "not_supported"
    offsetting_summary: str
    final_pay_exclusions: Tuple[str, ...]
    checklist: Tuple[str, ...]
    official_sources: Tuple[str, ...]
    statutory_basis_as_of: str


@dataclass(frozen=True)
class ValidationIssue:
    """One deterministic validation error or warning on a payroll CSV row."""

    row_index: int
    code: str
    severity: str  # "error" | "warning"
    message: str


@dataclass(frozen=True)
class NormalizedRow:
    """Validated, normalized monthly payroll row kept strictly local."""

    row_index: int
    employee_ref: str
    status: str
    relevant_income: Decimal
    expected_er: Decimal
    expected_ee: Decimal
    declared_er: Optional[Decimal]
    declared_ee: Optional[Decimal]
    er_voluntary: Optional[Decimal] = None
    ee_voluntary: Optional[Decimal] = None
    start_date: Optional[date] = None
    termination_date: Optional[date] = None

    @property
    def effective_er(self) -> Decimal:
        return self.declared_er if self.declared_er is not None else self.expected_er

    @property
    def effective_ee(self) -> Decimal:
        return self.declared_ee if self.declared_ee is not None else self.expected_ee


@dataclass
class ValidationReport:
    """Aggregate result of validating a local payroll CSV."""

    period: Optional[str]
    resolved_headers: Dict[str, str] = field(default_factory=dict)
    total_rows: int = 0
    valid_rows: int = 0
    status_counts: Counter = field(default_factory=Counter)
    total_relevant_income: Decimal = Decimal("0.00")
    total_expected_er: Decimal = Decimal("0.00")
    total_expected_ee: Decimal = Decimal("0.00")
    total_effective_er: Decimal = Decimal("0.00")
    total_effective_ee: Decimal = Decimal("0.00")
    total_er_voluntary: Decimal = Decimal("0.00")
    total_ee_voluntary: Decimal = Decimal("0.00")
    issues: List[ValidationIssue] = field(default_factory=list)
    normalized_rows: List[NormalizedRow] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == "warning")


@dataclass(frozen=True)
class TemplateInspection:
    """Header-only inspection result for a local blank CSV template."""

    template_file: str
    encoding_used: str
    has_utf8_bom: bool
    delimiter: str
    header_row_index: int
    headers: Tuple[str, ...]
    duplicate_headers: Tuple[str, ...]
    empty_header_indices: Tuple[int, ...]
    preamble_row_count: int


@dataclass(frozen=True)
class TemplateProfile:
    """Declarative mapping specification from normalized payroll rows to a target CSV template."""

    profile_name: str
    template_version: str = "custom"
    description: str = ""
    encoding: str = "utf-8-sig"
    delimiter: str = ","
    header_row_index: int = 1
    preserve_preamble_rows: bool = False
    date_format: str = "%Y-%m-%d"
    amount_format: str = "plain"  # "plain" | "comma"
    zero_ee_as_blank_for_statuses: Tuple[str, ...] = ("N",)
    zero_ee_as_blank_below_min_income: bool = False
    field_map: Dict[str, str] = field(default_factory=dict)
    status_map: Dict[str, str] = field(default_factory=dict)
    static_columns: Dict[str, str] = field(default_factory=dict)
    required_target_columns: Tuple[str, ...] = ()
    blank_fields_required_from_user: Tuple[str, ...] = ()
    notes: Tuple[str, ...] = ()


@dataclass(frozen=True)
class MappingResult:
    """Anonymized metadata returned after mapping (or dry-run validating) a payroll batch."""

    profile_name: str
    template_version: str
    template_matched: bool
    dry_run: bool
    output_path: Optional[str]
    output_column_count: int
    mapped_column_count: int
    unmapped_target_columns: Tuple[str, ...]
    blank_user_action_columns: Tuple[str, ...]
    rows_processed: int
    blanked_zero_ee_count: int
    preamble_rows_preserved: int
    encoding: str
    date_format: str
    amount_format: str
    warnings: Tuple[Dict[str, str], ...]
