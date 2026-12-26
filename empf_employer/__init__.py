"""eMPF Employer MCP (`empf-employer-mcp`) — local-first, zero-dependency Hong Kong MPF employer toolkit.

Covers the full Hong Kong employer MPF compliance lifecycle locally:
  - Deterministic statutory calculators (`empf_employer.rules`):
      regular monthly, regular non-monthly ($280/$1,000 per day),
      self-employed monthly/yearly ($85,200/$360,000/$18,000),
      Industry Scheme casual employee daily contribution scale ($10-$50),
      60-day new-hire enrolment checks, and 2025-05-01 termination/offsetting checks.
  - Strict privacy allowlist anonymization & atomic writes (`empf_employer.privacy`)
  - Local payroll CSV validation with flexible header aliases (`empf_employer.validator`)
  - Extensible blank CSV template inspection, profile drafting & mapping (`empf_employer.mapper`)
  - Offline source-pinned Hong Kong Employer & HR Knowledge Base (`empf_employer.knowledge`)
  - Zero-dependency JSON-RPC 2.0 stdio MCP server (`empf_employer.mcp_server`)
"""

from __future__ import annotations

__version__ = "0.7.0"

from .knowledge import (
    KnowledgeGuide,
    get_employer_guide,
    list_employer_guides,
    search_employer_knowledge,
)
from .models import (
    ContributionResult,
    EnrolmentEvaluation,
    HolidayEvaluation,
    MappingResult,
    NormalizedRow,
    TemplateInspection,
    TemplateProfile,
    TerminationEvaluation,
    ValidationIssue,
    ValidationReport,
)
from .portal_guide import PORTAL_SCENARIOS, build_portal_entry_guide
from .rules import (
    DAILY_MAX_RELEVANT_INCOME,
    DAILY_MIN_RELEVANT_INCOME,
    EMPLOYER_TAX_DEDUCTION_CAP_PCT,
    HK_PUBLIC_HOLIDAYS,
    INDUSTRY_SCHEME_CASUAL_SCALE,
    MAX_MANDATORY_CONTRIBUTION,
    MAX_RELEVANT_INCOME,
    MIN_RELEVANT_INCOME,
    OFFSETTING_TRANSITION_DATE,
    STATUTORY_BASIS_AS_OF,
    STATUTORY_RATE,
    STATUTORY_STALENESS_THRESHOLD_DAYS,
    SURCHARGE_RATE,
    URL_LABOUR_EASYCAL_EN,
    URL_LABOUR_EASYCAL_SC,
    URL_LABOUR_EASYCAL_TC,
    URL_OFFSETTING_SUBSIDY_TC,
    YEARLY_MAX_MANDATORY_CONTRIBUTION,
    YEARLY_MAX_RELEVANT_INCOME,
    YEARLY_MIN_RELEVANT_INCOME,
    calculate_casual_industry_mandatory,
    calculate_monthly_mandatory,
    calculate_mpf_by_regime,
    calculate_non_monthly_mandatory,
    calculate_self_employed_mandatory,
    calculate_voluntary_contributions,
    compute_relevant_income_breakdown,
    evaluate_employee_termination,
    evaluate_late_payment_surcharge,
    evaluate_new_hire_enrolment,
    evaluate_new_hire_holiday,
    get_staleness_warning,
    next_contribution_due_date,
    period_bounds,
    resolve_contribution_due_date,
    round_hkd,
    shift_to_next_hk_business_day,
)

__all__ = [
    "__version__",
    "STATUTORY_BASIS_AS_OF",
    "STATUTORY_STALENESS_THRESHOLD_DAYS",
    "OFFSETTING_TRANSITION_DATE",
    "MIN_RELEVANT_INCOME",
    "MAX_RELEVANT_INCOME",
    "STATUTORY_RATE",
    "SURCHARGE_RATE",
    "EMPLOYER_TAX_DEDUCTION_CAP_PCT",
    "HK_PUBLIC_HOLIDAYS",
    "URL_LABOUR_EASYCAL_TC",
    "URL_LABOUR_EASYCAL_EN",
    "URL_LABOUR_EASYCAL_SC",
    "URL_OFFSETTING_SUBSIDY_TC",
    "MAX_MANDATORY_CONTRIBUTION",
    "DAILY_MIN_RELEVANT_INCOME",
    "DAILY_MAX_RELEVANT_INCOME",
    "YEARLY_MIN_RELEVANT_INCOME",
    "YEARLY_MAX_RELEVANT_INCOME",
    "YEARLY_MAX_MANDATORY_CONTRIBUTION",
    "INDUSTRY_SCHEME_CASUAL_SCALE",
    "KnowledgeGuide",
    "list_employer_guides",
    "get_employer_guide",
    "search_employer_knowledge",
    "ContributionResult",
    "EnrolmentEvaluation",
    "HolidayEvaluation",
    "TerminationEvaluation",
    "MappingResult",
    "NormalizedRow",
    "TemplateInspection",
    "TemplateProfile",
    "ValidationIssue",
    "ValidationReport",
    "PORTAL_SCENARIOS",
    "build_portal_entry_guide",
    "round_hkd",
    "calculate_monthly_mandatory",
    "calculate_non_monthly_mandatory",
    "calculate_self_employed_mandatory",
    "calculate_casual_industry_mandatory",
    "calculate_mpf_by_regime",
    "calculate_voluntary_contributions",
    "compute_relevant_income_breakdown",
    "evaluate_late_payment_surcharge",
    "evaluate_new_hire_holiday",
    "evaluate_new_hire_enrolment",
    "evaluate_employee_termination",
    "get_staleness_warning",
    "next_contribution_due_date",
    "resolve_contribution_due_date",
    "shift_to_next_hk_business_day",
    "period_bounds",
]
