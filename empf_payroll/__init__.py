"""eMPF Employer Payroll MCP — local-first, zero-dependency Hong Kong MPF tooling.

Built cleanly around:
  - Deterministic Decimal statutory MPF calculation (`empf_payroll.rules`)
  - Privacy-first allowlist anonymization & safe atomic writes (`empf_payroll.privacy`)
  - Local payroll CSV validation with flexible header aliasing (`empf_payroll.validator`)
  - Extensible CSV template inspection, profile drafting & mapping (`empf_payroll.mapper`)
  - Offline Hong Kong Employer & HR MPF Knowledge Base (`empf_payroll.knowledge`)
  - Local Bulk Upload preparation adapter (`empf_payroll.adapters`)
  - Zero-dependency JSON-RPC 2.0 stdio MCP server (`empf_payroll.mcp_server`)
"""

from __future__ import annotations

__version__ = "0.3.0"

from .knowledge import (
    KnowledgeGuide,
    get_employer_guide,
    list_employer_guides,
    search_employer_knowledge,
)
from .models import (
    ContributionResult,
    HolidayEvaluation,
    MappingResult,
    NormalizedRow,
    TemplateInspection,
    TemplateProfile,
    ValidationIssue,
    ValidationReport,
)
from .rules import (
    MAX_MANDATORY_CONTRIBUTION,
    MAX_RELEVANT_INCOME,
    MIN_RELEVANT_INCOME,
    STATUTORY_RATE,
    calculate_monthly_mandatory,
    evaluate_new_hire_holiday,
    next_contribution_due_date,
    period_bounds,
    round_hkd,
)

__all__ = [
    "__version__",
    "KnowledgeGuide",
    "list_employer_guides",
    "get_employer_guide",
    "search_employer_knowledge",
    "ContributionResult",
    "HolidayEvaluation",
    "MappingResult",
    "NormalizedRow",
    "TemplateInspection",
    "TemplateProfile",
    "ValidationIssue",
    "ValidationReport",
    "MIN_RELEVANT_INCOME",
    "MAX_RELEVANT_INCOME",
    "STATUTORY_RATE",
    "MAX_MANDATORY_CONTRIBUTION",
    "round_hkd",
    "calculate_monthly_mandatory",
    "evaluate_new_hire_holiday",
    "next_contribution_due_date",
    "period_bounds",
]
