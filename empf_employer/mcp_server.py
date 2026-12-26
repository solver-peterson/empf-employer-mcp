"""Zero-dependency MCP server (JSON-RPC 2.0 over stdio) for eMPF Employer MCP (`empf-employer-mcp`).

Covers the full Hong Kong employer MPF lifecycle locally:
  - Enrolment eligibility, 60-day deadline & scheme regime routing (`check_new_hire_enrolment`)
  - Exact Decimal statutory calculations across 5 regimes (`calculate_mpf`)
  - Local payroll CSV validation & normalized export (`validate_payroll_csv`, `export_normalized_payroll_csv`)
  - Extensible blank CSV template inspection, profile drafting & mapping
  - Termination reporting deadline & 1 May 2025 offsetting transition (`check_employee_termination`)
  - Source-pinned offline Hong Kong Employer & HR Knowledge Base (Tools + MCP Resources)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, Collection, Dict, List, Optional

from . import __version__
from .knowledge import (
    get_all_guides,
    get_employer_guide,
    get_guide_by_uri,
    list_employer_guides,
    search_employer_knowledge,
)
from .mapper import (
    TemplateMappingError,
    draft_mapping_profile,
    inspect_csv_template,
    load_mapping_profile,
    map_to_template_csv,
    validate_mapping_profile,
)
from .portal_guide import PORTAL_SCENARIOS, build_portal_entry_guide
from .privacy import (
    atomic_write_text,
    check_overwrite_protection,
    serialize_mapping_result,
    serialize_template_inspection,
    serialize_validation_report,
)
from decimal import Decimal
from .rules import (
    SUPPORTED_REGIMES,
    calculate_mpf_by_regime,
    calculate_voluntary_contributions,
    compute_relevant_income_breakdown,
    evaluate_employee_termination,
    evaluate_late_payment_surcharge,
    evaluate_new_hire_enrolment,
    get_staleness_warning,
    parse_hkd,
    parse_iso_date,
    parse_period,
    resolve_contribution_due_date,
)
from datetime import date
from .validator import validate_csv, write_normalized_csv

SERVER_NAME = "empf-employer-mcp"
SERVER_VERSION = __version__
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = frozenset({"2024-11-05", "2025-03-26", "2025-06-18"})

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "calculate_mpf",
        "description": (
            "Calculate statutory Hong Kong MPF mandatory contributions using exact Decimal math "
            "across 5 supported regimes: 'regular_monthly' ($7,100/$30,000), 'regular_non_monthly' "
            "($280/$1,000 x wage_period_days), 'self_employed_monthly', 'self_employed_yearly' "
            "($85,200/$360,000/$18,000), and 'casual_industry' (official MPFA 9-band daily scale $10-$50)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "relevant_income_hkd": {
                    "type": "string",
                    "description": "Relevant income in HKD for the period (e.g. '20000' or '400000').",
                },
                "regime": {
                    "type": "string",
                    "enum": sorted(SUPPORTED_REGIMES),
                    "description": "Calculation regime (default 'regular_monthly').",
                    "default": "regular_monthly",
                },
                "is_new_hire": {
                    "type": "boolean",
                    "description": "Optional (regular_monthly). Includes a 30-day holiday reminder.",
                    "default": False,
                },
                "start_date": {
                    "type": "string",
                    "description": "Optional YYYY-MM-DD start date for regular_monthly calendar holiday check.",
                },
                "period": {
                    "type": "string",
                    "description": "Optional YYYY-MM period paired with start_date.",
                },
                "wage_period_days": {
                    "type": "integer",
                    "description": "Required for regime='regular_non_monthly' (number of calendar days in wage period, e.g. 7 for weekly).",
                    "minimum": 1,
                },
                "working_days": {
                    "type": "integer",
                    "description": "Optional for regime='casual_industry' (number of working days in period, default 1).",
                    "default": 1,
                    "minimum": 1,
                },
                "er_voluntary_hkd": {"type": "string", "description": "Optional fixed employer voluntary contribution (ERVC) in HKD."},
                "er_voluntary_rate_pct": {"type": "string", "description": "Optional uncapped employer voluntary rate (% of relevant income)."},
                "ee_voluntary_hkd": {"type": "string", "description": "Optional fixed employee voluntary contribution (EEVC) in HKD."},
                "ee_voluntary_rate_pct": {"type": "string", "description": "Optional uncapped employee voluntary rate (% of relevant income)."},
                "payment_date": {"type": "string", "description": "Optional actual/planned payment date (YYYY-MM-DD) to check late 5% statutory surcharge."},
                "income_breakdown": {"type": "object", "description": "Optional pay items dict (base_salary, commission, bonus, allowances, overtime_pay, leave_pay, payment_in_lieu_of_notice, severance_payment, long_service_payment)."},
            },
            "required": ["relevant_income_hkd"],
        },
    },
    {
        "name": "check_new_hire_enrolment",
        "description": (
            "Evaluate Hong Kong MPF enrolment eligibility, 60-day statutory deadline countdown, "
            "30-day contribution holiday, and scheme regime routing (Master Trust, Industry Scheme "
            "casual, Self-Employed, or explicit ORSO unsupported warning)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "start_date": {
                    "type": "string",
                    "description": "Employment / self-employment start date in YYYY-MM-DD format.",
                },
                "age": {
                    "type": "integer",
                    "description": "Optional employee age in years (statutory mandatory coverage is 18-64).",
                    "minimum": 0,
                },
                "as_of_date": {
                    "type": "string",
                    "description": "Optional reference date (YYYY-MM-DD) to compute days remaining / overdue status.",
                },
                "period": {
                    "type": "string",
                    "description": "Optional YYYY-MM period to evaluate calendar-month 30-day holiday.",
                },
                "employee_category": {
                    "type": "string",
                    "enum": ["regular", "casual", "self_employed"],
                    "default": "regular",
                },
                "scheme_type": {
                    "type": "string",
                    "enum": ["master_trust", "industry_scheme", "orso"],
                    "default": "master_trust",
                },
                "is_domestic_helper": {
                    "type": "boolean",
                    "default": False,
                },
                "expected_duration_days": {
                    "type": "integer",
                    "description": "Optional expected continuous calendar days of employment (regular staff <60 days generally exempt).",
                    "minimum": 1,
                },
                "overseas_visa_months": {
                    "type": "integer",
                    "description": "Optional permitted stay in months on Immigration visa/permit (<= 13 months generally exempt under Cap. 485 s.4(3)).",
                    "minimum": 1,
                },
                "has_overseas_retirement_scheme": {
                    "type": "boolean",
                    "description": "Optional flag if expatriate employee is covered by an overseas retirement scheme.",
                    "default": False,
                },
            },
            "required": ["start_date"],
        },
    },
    {
        "name": "check_employee_termination",
        "description": (
            "Evaluate employee termination reporting deadline (10th of next month for regular staff; "
            "not required for Industry Scheme casual staff), final pay Relevant Income exclusions "
            "(PILN/SP/LSP), and 1 May 2025 Abolition of MPF Offsetting transition classification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "start_date": {
                    "type": "string",
                    "description": "Employment start date in YYYY-MM-DD format.",
                },
                "termination_date": {
                    "type": "string",
                    "description": "Last date of employment in YYYY-MM-DD format.",
                },
                "scheme_type": {
                    "type": "string",
                    "enum": ["master_trust", "industry_scheme", "orso"],
                    "default": "master_trust",
                },
                "employee_category": {
                    "type": "string",
                    "enum": ["regular", "casual"],
                    "default": "regular",
                },
            },
            "required": ["start_date", "termination_date"],
        },
    },
    {
        "name": "get_portal_entry_guide",
        "description": (
            "Generate a manual eMPF Employer Portal (portal.empf.org.hk) entry checklist with "
            "verified public navigation paths and copy-ready field values (including leaving EEMC "
            "blank during the 30-day contribution holiday). Stateless, Zero-PII, and never "
            "automates login, iAM Smart, or OTP."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scenario": {
                    "type": "string",
                    "enum": sorted(PORTAL_SCENARIOS),
                    "default": "monthly_contribution",
                    "description": "Employer portal workflow: monthly_contribution, new_hire_enrolment, or employee_termination.",
                },
                "relevant_income_hkd": {
                    "type": "string",
                    "description": "Required for monthly_contribution. Relevant income in HKD.",
                },
                "regime": {
                    "type": "string",
                    "enum": sorted(SUPPORTED_REGIMES),
                    "default": "regular_monthly",
                },
                "is_new_hire": {"type": "boolean", "default": False},
                "start_date": {
                    "type": "string",
                    "description": "YYYY-MM-DD employment start date (required for new_hire_enrolment & employee_termination; optional for monthly_contribution holiday check).",
                },
                "period": {
                    "type": "string",
                    "description": "Optional YYYY-MM contribution period (computes contribution due date and holiday check).",
                },
                "wage_period_days": {"type": "integer", "minimum": 1},
                "working_days": {"type": "integer", "default": 1, "minimum": 1},
                "termination_date": {
                    "type": "string",
                    "description": "Required for employee_termination (YYYY-MM-DD).",
                },
                "as_of_date": {
                    "type": "string",
                    "description": "Optional YYYY-MM-DD reference date for new_hire_enrolment countdown.",
                },
                "age": {"type": "integer", "minimum": 0},
                "employee_category": {
                    "type": "string",
                    "enum": ["regular", "casual", "self_employed"],
                    "default": "regular",
                },
                "scheme_type": {
                    "type": "string",
                    "enum": ["master_trust", "industry_scheme", "orso"],
                    "default": "master_trust",
                },
                "is_domestic_helper": {"type": "boolean", "default": False},
                "expected_duration_days": {"type": "integer", "minimum": 1},
                "er_voluntary_hkd": {"type": "string"},
                "er_voluntary_rate_pct": {"type": "string"},
                "ee_voluntary_hkd": {"type": "string"},
                "ee_voluntary_rate_pct": {"type": "string"},
                "payment_date": {"type": "string"},
                "income_breakdown": {"type": "object"},
                "overseas_visa_months": {"type": "integer", "minimum": 1},
                "has_overseas_retirement_scheme": {"type": "boolean", "default": False},
            },
            "required": ["scenario"],
        },
    },
    {
        "name": "validate_payroll_csv",
        "description": (
            "Validate a local monthly payroll CSV against HK MPF statutory rules. "
            "Supports flexible header aliases and returns an anonymized summary by default "
            "(zero employee IDs or individual salaries)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Path to the local payroll CSV.",
                },
                "period": {
                    "type": "string",
                    "description": "Optional contribution period in YYYY-MM format.",
                },
                "anonymize_summary": {
                    "type": "boolean",
                    "description": "Keep true to prevent employee references and row details from entering AI context.",
                    "default": True,
                },
            },
            "required": ["input_path"],
        },
    },
    {
        "name": "export_normalized_payroll_csv",
        "description": (
            "Validate a local payroll CSV and, only when error_count == 0, atomically write "
            "a verified intermediate CSV to output_path. Refuses to overwrite input_path and "
            "returns only an anonymized summary."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Path to the local source payroll CSV.",
                },
                "output_path": {
                    "type": "string",
                    "description": "Destination path for the normalized CSV (must differ from input_path).",
                },
                "period": {
                    "type": "string",
                    "description": "Optional contribution period in YYYY-MM format.",
                },
            },
            "required": ["input_path", "output_path"],
        },
    },
    {
        "name": "inspect_template_headers",
        "description": (
            "Inspect ONLY the header row of a local blank CSV template to understand its "
            "columns before building a mapping profile. Never reads or returns data rows."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "template_path": {
                    "type": "string",
                    "description": "Path to the local blank CSV template.",
                },
                "encoding": {"type": "string", "default": "utf-8-sig"},
                "delimiter": {"type": "string", "default": ","},
                "header_row_index": {"type": "integer", "default": 1, "minimum": 1},
            },
            "required": ["template_path"],
        },
    },
    {
        "name": "draft_mapping_profile",
        "description": (
            "Generate a human-reviewable mapping profile JSON draft from a local blank CSV "
            "template's headers using conservative heuristic suggestions. Optionally writes "
            "the draft atomically to output_profile_path (refuses to overwrite template_path)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "template_path": {"type": "string"},
                "profile_name": {"type": "string", "default": "local-custom-template"},
                "template_version": {"type": "string", "default": "custom"},
                "encoding": {"type": "string", "default": "utf-8-sig"},
                "delimiter": {"type": "string", "default": ","},
                "header_row_index": {"type": "integer", "default": 1, "minimum": 1},
                "output_profile_path": {"type": "string"},
            },
            "required": ["template_path"],
        },
    },
    {
        "name": "validate_mapping_profile",
        "description": (
            "Validate a local mapping profile JSON (and optionally check alignment against a "
            "local blank CSV template) without reading any payroll data."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile_path": {"type": "string"},
                "template_path": {"type": "string"},
            },
            "required": ["profile_path"],
        },
    },
    {
        "name": "export_mapped_template_csv",
        "description": (
            "Validate a local payroll CSV and, when error_count == 0 and the mapping profile "
            "passes validation, map rows into the target CSV template layout (supports dry_run). "
            "Refuses to overwrite input_path, profile_path, or template_path; returns only an "
            "anonymized summary (zero employee IDs, salaries, or static column values)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {"type": "string"},
                "profile_path": {"type": "string"},
                "output_path": {"type": "string"},
                "template_path": {"type": "string"},
                "period": {"type": "string"},
                "dry_run": {"type": "boolean", "default": False},
            },
            "required": ["input_path", "profile_path"],
        },
    },
    {
        "name": "list_employer_guides",
        "description": (
            "List all offline source-pinned Hong Kong MPF & eMPF employer/HR guides in the "
            "built-in knowledge base (plus any optional local guides in EMPF_EXTRA_KNOWLEDGE_DIR)."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_employer_guide",
        "description": (
            "Read a full offline Hong Kong MPF / eMPF employer guide by guide_id with exact "
            "official MPFA / Labour Department / Cap. 485 & Cap. 57 source URLs and last_verified date."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "guide_id": {"type": "string"},
            },
            "required": ["guide_id"],
        },
    },
    {
        "name": "search_employer_knowledge",
        "description": (
            "Search the offline Hong Kong MPF & eMPF employer/HR knowledge base in English, "
            "Traditional Chinese, Simplified Chinese, or everyday Cantonese payroll terms "
            "(e.g. '幾時要供', '董事袍金', '臨時工', '取消對沖', '代通知金', '免供期')."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 3, "minimum": 1, "maximum": 10},
            },
            "required": ["query"],
        },
    },
]


_BASE_OUTPUT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": True,
}

_TOOL_OUTPUT_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "calculate_mpf": {
        "type": "object",
        "properties": {
            "ok": {"type": "boolean"},
            "regime": {"type": "string"},
            "relevant_income_hkd": {"type": "string"},
            "band": {"type": "string"},
            "employer_mandatory_hkd": {"type": "string"},
            "employee_mandatory_hkd": {"type": "string"},
            "total_mandatory_hkd": {"type": "string"},
            "contribution_due_date": {"type": ["string", "null"]},
            "contribution_due_date_note": {"type": ["string", "null"]},
            "statutory_basis_as_of": {"type": "string"},
            "staleness_warning": {"type": ["string", "null"]},
            "official_sources": {"type": "array", "items": {"type": "string"}},
            "notes": {"type": "array", "items": {"type": "string"}},
            "holiday_evaluation": {"type": "object"},
        },
        "required": [
            "ok",
            "regime",
            "relevant_income_hkd",
            "band",
            "employer_mandatory_hkd",
            "employee_mandatory_hkd",
            "total_mandatory_hkd",
        ],
        "additionalProperties": True,
    },
    "check_new_hire_enrolment": {
        "type": "object",
        "properties": {
            "ok": {"type": "boolean"},
            "supported": {"type": "boolean"},
            "enrolment_required": {"type": ["boolean", "null"]},
            "recommended_regime": {"type": "string"},
            "enrolment_deadline": {"type": ["string", "null"]},
            "days_until_deadline": {"type": ["integer", "null"]},
            "deadline_status": {"type": "string"},
            "reasons": {"type": "array", "items": {"type": "string"}},
            "checklist": {"type": "array", "items": {"type": "string"}},
            "official_sources": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["ok", "supported", "recommended_regime", "deadline_status"],
        "additionalProperties": True,
    },
    "check_employee_termination": {
        "type": "object",
        "properties": {
            "ok": {"type": "boolean"},
            "supported": {"type": "boolean"},
            "reporting_required_to_empf": {"type": "boolean"},
            "reporting_deadline": {"type": ["string", "null"]},
            "offsetting_transition_status": {"type": "string"},
            "offsetting_summary": {"type": "string"},
            "final_pay_exclusions": {"type": "array", "items": {"type": "string"}},
            "checklist": {"type": "array", "items": {"type": "string"}},
            "official_sources": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["ok", "supported", "reporting_required_to_empf", "offsetting_transition_status"],
        "additionalProperties": True,
    },
    "get_portal_entry_guide": {
        "type": "object",
        "properties": {
            "ok": {"type": "boolean"},
            "scenario": {"type": "string"},
            "supported": {"type": "boolean"},
            "portal_path": {"type": "object"},
            "field_entries": {"type": "array", "items": {"type": "object"}},
            "calculation": {"type": "object"},
            "evaluation": {"type": "object"},
            "steps_zh_hant": {"type": "array", "items": {"type": "string"}},
            "steps_en": {"type": "array", "items": {"type": "string"}},
            "human_review_required": {"type": "boolean"},
            "official_sources": {"type": "array", "items": {"type": "string"}},
            "statutory_basis_as_of": {"type": "string"},
            "staleness_warning": {"type": ["string", "null"]},
        },
        "required": [
            "ok",
            "scenario",
            "supported",
            "portal_path",
            "field_entries",
            "human_review_required",
        ],
        "additionalProperties": True,
    },
    "validate_payroll_csv": _BASE_OUTPUT_SCHEMA,
    "export_normalized_payroll_csv": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "exported": {"type": "boolean"}, "output_path": {"type": "string"}},
        "required": ["ok"],
        "additionalProperties": True,
    },
    "inspect_template_headers": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "column_count": {"type": "integer"}, "headers": {"type": "array", "items": {"type": "string"}}},
        "required": ["ok"],
        "additionalProperties": True,
    },
    "draft_mapping_profile": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "saved": {"type": "boolean"}, "profile_draft": {"type": "object"}},
        "required": ["ok"],
        "additionalProperties": True,
    },
    "validate_mapping_profile": _BASE_OUTPUT_SCHEMA,
    "export_mapped_template_csv": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "dry_run": {"type": "boolean"}, "exported": {"type": "boolean"}},
        "required": ["ok"],
        "additionalProperties": True,
    },
    "list_employer_guides": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "count": {"type": "integer"}, "guides": {"type": "array", "items": {"type": "object"}}},
        "required": ["ok", "count", "guides"],
        "additionalProperties": True,
    },
    "get_employer_guide": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "guide_id": {"type": "string"}, "content_md": {"type": "string"}},
        "required": ["ok"],
        "additionalProperties": True,
    },
    "search_employer_knowledge": {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}, "query": {"type": "string"}, "matches": {"type": "array", "items": {"type": "object"}}},
        "required": ["ok"],
        "additionalProperties": True,
    },
}

for _tool in TOOLS:
    _tool["outputSchema"] = _TOOL_OUTPUT_SCHEMAS.get(_tool["name"], _BASE_OUTPUT_SCHEMA)


def _text_result(payload: Dict[str, Any], *, is_error: bool = False) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }
        ],
        "isError": is_error,
    }
    if not is_error:
        result["structuredContent"] = payload
    return result


def _require_str(args: Dict[str, Any], key: str) -> Optional[str]:
    val = args.get(key)
    if isinstance(val, str) and val.strip():
        return val.strip()
    return None


def _validate_positive_int(value: Any, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1")
    return value


def _call_calculate_mpf(args: Dict[str, Any]) -> Dict[str, Any]:
    breakdown_result = None
    raw_income = args.get("relevant_income_hkd")
    if isinstance(args.get("income_breakdown"), dict) and args["income_breakdown"]:
        try:
            breakdown_result = compute_relevant_income_breakdown(args["income_breakdown"])
        except ValueError as exc:
            return _text_result({"ok": False, "error": str(exc)}, is_error=True)
        if raw_income is None or str(raw_income).strip() == "":
            raw_income = breakdown_result["relevant_income_hkd"]

    income = parse_hkd(raw_income)
    if income is None or income < 0:
        return _text_result(
            {"ok": False, "error": "relevant_income_hkd must be a non-negative HKD decimal"},
            is_error=True,
        )

    regime = str(args.get("regime", "regular_monthly") or "regular_monthly").strip().lower()
    start_date_raw = args.get("start_date")
    start_dt = None
    if start_date_raw is not None and str(start_date_raw).strip() != "":
        start_dt = parse_iso_date(str(start_date_raw))
        if start_dt is None:
            return _text_result(
                {"ok": False, "error": "start_date must be a valid YYYY-MM-DD calendar date"},
                is_error=True,
            )

    period_raw = args.get("period")
    period: Optional[str] = None
    if period_raw is not None and str(period_raw).strip() != "":
        period = str(period_raw).strip()
        try:
            parse_period(period)
        except ValueError as exc:
            return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    payment_date_raw = args.get("payment_date")
    pay_dt = None
    if payment_date_raw is not None and str(payment_date_raw).strip() != "":
        pay_dt = parse_iso_date(str(payment_date_raw))
        if pay_dt is None:
            return _text_result(
                {"ok": False, "error": "payment_date must be a valid YYYY-MM-DD calendar date"},
                is_error=True,
            )
        if period is None:
            return _text_result(
                {"ok": False, "error": "period is required when payment_date is supplied"},
                is_error=True,
            )

    wage_period_days = args.get("wage_period_days")
    working_days = args.get("working_days", 1)
    try:
        if wage_period_days is not None:
            wage_period_days = _validate_positive_int(wage_period_days, "wage_period_days")
        working_days_int = _validate_positive_int(working_days, "working_days")
        result = calculate_mpf_by_regime(
            income,
            regime=regime,
            is_new_hire=bool(args.get("is_new_hire", False)),
            start_date=start_dt,
            period=period,
            wage_period_days=wage_period_days,
            working_days=working_days_int,
        )
        vol = calculate_voluntary_contributions(
            result.relevant_income,
            er_voluntary_hkd=args.get("er_voluntary_hkd"),
            er_voluntary_rate_pct=args.get("er_voluntary_rate_pct"),
            ee_voluntary_hkd=args.get("ee_voluntary_hkd"),
            ee_voluntary_rate_pct=args.get("ee_voluntary_rate_pct"),
            er_mandatory_hkd=result.employer_mandatory,
        )
    except ValueError as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    stale_warn = get_staleness_warning()
    notes_list = list(result.notes)
    if stale_warn:
        notes_list.append(stale_warn)

    due_info = resolve_contribution_due_date(period, start_date=start_dt, regime=result.regime) if period is not None else None
    due_date = due_info["effective_due_date"] if due_info else None
    due_date_note = due_info["note_en"] if due_info else None
    vol_total_dec = Decimal(vol["total_voluntary_hkd"])
    late_payment = None
    if pay_dt is not None and due_info is not None:
        late_payment = evaluate_late_payment_surcharge(
            mandatory_total=result.total_mandatory,
            effective_due_date=date.fromisoformat(due_info["effective_due_date"]),
            payment_date=pay_dt,
            voluntary_total=vol_total_dec,
        )

    payload: Dict[str, Any] = {
        "ok": True,
        "regime": result.regime,
        "relevant_income_hkd": f"{result.relevant_income:.2f}",
        "band": result.band,
        "employer_mandatory_hkd": f"{result.employer_mandatory:.2f}",
        "employee_mandatory_hkd": f"{result.employee_mandatory:.2f}",
        "total_mandatory_hkd": f"{result.total_mandatory:.2f}",
        "employer_voluntary_hkd": vol["employer_voluntary_hkd"],
        "employee_voluntary_hkd": vol["employee_voluntary_hkd"],
        "total_voluntary_hkd": vol["total_voluntary_hkd"],
        "grand_total_hkd": f"{(result.total_mandatory + vol_total_dec):.2f}",
        "exceeds_15pct_tax_deduction_cap": vol["exceeds_15pct_tax_deduction_cap"],
        "contribution_due_date": due_date,
        "standard_period_due_date": due_info["standard_effective_due_date"] if due_info else None,
        "is_first_contribution_grace": bool(due_info["is_first_contribution_grace"]) if due_info else False,
        "contribution_due_date_note": due_date_note,
        "late_payment": late_payment,
        "income_breakdown": breakdown_result,
        "statutory_basis_as_of": result.statutory_basis_as_of,
        "staleness_warning": stale_warn,
        "official_sources": list(result.official_sources),
        "notes": notes_list,
    }
    if result.holiday is not None:
        payload["holiday_evaluation"] = {
            "start_date": result.holiday.start_date.isoformat(),
            "day_30_date": result.holiday.day_30_date.isoformat(),
            "first_calendar_ee_period": result.holiday.first_calendar_ee_period,
            "period": result.holiday.period,
            "ee_exempt_for_calendar_period": result.holiday.ee_exempt_for_calendar_period,
        }
    return _text_result(payload)


def _call_check_new_hire_enrolment(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_start = _require_str(args, "start_date")
    if not raw_start:
        return _text_result({"ok": False, "error": "start_date is required (YYYY-MM-DD)"}, is_error=True)
    start_dt = parse_iso_date(raw_start)
    if start_dt is None:
        return _text_result({"ok": False, "error": "start_date must be a valid YYYY-MM-DD date"}, is_error=True)

    as_of_dt = None
    raw_as_of = _require_str(args, "as_of_date")
    if raw_as_of:
        as_of_dt = parse_iso_date(raw_as_of)
        if as_of_dt is None:
            return _text_result({"ok": False, "error": "as_of_date must be a valid YYYY-MM-DD date"}, is_error=True)

    period = _require_str(args, "period")
    age = args.get("age")
    if age is not None and (not isinstance(age, int) or isinstance(age, bool) or age < 0):
        return _text_result({"ok": False, "error": "age must be a non-negative integer"}, is_error=True)

    duration = args.get("expected_duration_days")
    if duration is not None:
        try:
            duration = _validate_positive_int(duration, "expected_duration_days")
        except ValueError as exc:
            return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    visa_months = args.get("overseas_visa_months")
    if visa_months is not None:
        try:
            visa_months = _validate_positive_int(visa_months, "overseas_visa_months")
        except ValueError as exc:
            return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    try:
        ev = evaluate_new_hire_enrolment(
            start_dt,
            age=age,
            as_of_date=as_of_dt,
            period=period,
            employee_category=str(args.get("employee_category", "regular") or "regular"),
            scheme_type=str(args.get("scheme_type", "master_trust") or "master_trust"),
            is_domestic_helper=bool(args.get("is_domestic_helper", False)),
            expected_duration_days=duration,
            overseas_visa_months=visa_months,
            has_overseas_retirement_scheme=bool(args.get("has_overseas_retirement_scheme", False)),
        )
    except ValueError as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    payload: Dict[str, Any] = {
        "ok": True,
        "supported": ev.supported,
        "enrolment_required": ev.enrolment_required,
        "recommended_regime": ev.recommended_regime,
        "scheme_type": ev.scheme_type,
        "employee_category": ev.employee_category,
        "start_date": ev.start_date.isoformat(),
        "enrolment_deadline": ev.enrolment_deadline.isoformat() if ev.enrolment_deadline else None,
        "days_until_deadline": ev.days_until_deadline,
        "deadline_status": ev.deadline_status,
        "reasons": list(ev.reasons),
        "checklist": list(ev.checklist),
        "official_sources": list(ev.official_sources),
        "statutory_basis_as_of": ev.statutory_basis_as_of,
        "staleness_warning": get_staleness_warning(),
    }
    if ev.holiday is not None:
        payload["holiday_evaluation"] = {
            "day_30_date": ev.holiday.day_30_date.isoformat(),
            "first_calendar_ee_period": ev.holiday.first_calendar_ee_period,
            "period": ev.holiday.period,
            "ee_exempt_for_calendar_period": ev.holiday.ee_exempt_for_calendar_period,
        }
    return _text_result(payload)


def _call_check_employee_termination(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_start = _require_str(args, "start_date")
    raw_term = _require_str(args, "termination_date")
    if not raw_start or not raw_term:
        return _text_result(
            {"ok": False, "error": "start_date and termination_date are required (YYYY-MM-DD)"},
            is_error=True,
        )
    start_dt = parse_iso_date(raw_start)
    term_dt = parse_iso_date(raw_term)
    if start_dt is None or term_dt is None:
        return _text_result(
            {"ok": False, "error": "start_date and termination_date must be valid YYYY-MM-DD dates"},
            is_error=True,
        )

    try:
        ev = evaluate_employee_termination(
            start_dt,
            term_dt,
            scheme_type=str(args.get("scheme_type", "master_trust") or "master_trust"),
            employee_category=str(args.get("employee_category", "regular") or "regular"),
        )
    except ValueError as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    return _text_result(
        {
            "ok": True,
            "supported": ev.supported,
            "scheme_type": ev.scheme_type,
            "employee_category": ev.employee_category,
            "start_date": ev.start_date.isoformat(),
            "termination_date": ev.termination_date.isoformat(),
            "reporting_required_to_empf": ev.reporting_required_to_empf,
            "reporting_deadline": ev.reporting_deadline,
            "reporting_deadline_note": ev.reporting_deadline_note,
            "offsetting_transition_status": ev.offsetting_transition_status,
            "offsetting_summary": ev.offsetting_summary,
            "final_pay_exclusions": list(ev.final_pay_exclusions),
            "checklist": list(ev.checklist),
            "official_sources": list(ev.official_sources),
            "statutory_basis_as_of": ev.statutory_basis_as_of,
            "staleness_warning": get_staleness_warning(),
        }
    )


def _call_validate_payroll_csv(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_path = _require_str(args, "input_path")
    if not raw_path:
        return _text_result({"ok": False, "error": "input_path is required"}, is_error=True)
    in_path = Path(raw_path).expanduser().resolve()
    if not in_path.is_file():
        return _text_result({"ok": False, "error": "input_path does not exist or is not a file"}, is_error=True)

    period = _require_str(args, "period")
    anonymize = bool(args.get("anonymize_summary", True))
    try:
        report = validate_csv(in_path, period=period)
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    return _text_result(serialize_validation_report(report, anonymize=anonymize))


def _call_export_normalized_csv(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_in = _require_str(args, "input_path")
    raw_out = _require_str(args, "output_path")
    if not raw_in or not raw_out:
        return _text_result({"ok": False, "error": "input_path and output_path are required"}, is_error=True)

    in_path = Path(raw_in).expanduser().resolve()
    out_path = Path(raw_out).expanduser().resolve()
    try:
        check_overwrite_protection(out_path, [in_path])
    except ValueError as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    if not in_path.is_file():
        return _text_result({"ok": False, "error": "input_path does not exist or is not a file"}, is_error=True)

    period = _require_str(args, "period")
    try:
        report = validate_csv(in_path, period=period)
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    summary = serialize_validation_report(report, anonymize=True)
    if report.error_count > 0:
        summary["exported"] = False
        summary["reason"] = "Validation errors present; normalized CSV was not written."
        return _text_result(summary, is_error=True)

    written = write_normalized_csv(report, out_path)
    summary["exported"] = True
    summary["output_path"] = str(written)
    return _text_result(summary)


def _call_inspect_template_headers(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_tpl = _require_str(args, "template_path")
    if not raw_tpl:
        return _text_result({"ok": False, "error": "template_path is required"}, is_error=True)

    tpl_path = Path(raw_tpl).expanduser().resolve()
    if not tpl_path.is_file():
        return _text_result(
            {"ok": False, "error": "template_path does not exist or is not a file"},
            is_error=True,
        )

    encoding = str(args.get("encoding", "utf-8-sig") or "utf-8-sig")
    delimiter = str(args.get("delimiter", ","))
    try:
        header_row = _validate_positive_int(args.get("header_row_index", 1), "header_row_index")
        inspection = inspect_csv_template(
            tpl_path,
            encoding=encoding,
            delimiter=delimiter,
            header_row_index=header_row,
        )
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    return _text_result(serialize_template_inspection(inspection))


def _call_draft_mapping_profile(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_tpl = _require_str(args, "template_path")
    if not raw_tpl:
        return _text_result({"ok": False, "error": "template_path is required"}, is_error=True)
    tpl_path = Path(raw_tpl).expanduser().resolve()
    if not tpl_path.is_file():
        return _text_result(
            {"ok": False, "error": "template_path does not exist or is not a file"},
            is_error=True,
        )

    out_prof_raw = _require_str(args, "output_profile_path")
    out_prof_path: Optional[Path] = None
    if out_prof_raw is not None:
        out_prof_path = Path(out_prof_raw).expanduser().resolve()
        try:
            check_overwrite_protection(out_prof_path, [tpl_path])
        except ValueError as exc:
            return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    encoding = str(args.get("encoding", "utf-8-sig") or "utf-8-sig")
    delimiter = str(args.get("delimiter", ","))
    profile_name = str(args.get("profile_name", "local-custom-template") or "local-custom-template")
    template_version = str(args.get("template_version", "custom") or "custom")
    try:
        header_row = _validate_positive_int(args.get("header_row_index", 1), "header_row_index")
        draft = draft_mapping_profile(
            tpl_path,
            profile_name=profile_name,
            template_version=template_version,
            encoding=encoding,
            delimiter=delimiter,
            header_row_index=header_row,
        )
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    if out_prof_path is not None:
        written = atomic_write_text(
            out_prof_path,
            json.dumps(draft["profile_draft"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        draft["saved"] = True
        draft["output_profile_path"] = str(written)
    else:
        draft["saved"] = False

    return _text_result(draft)


def _call_validate_mapping_profile(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_prof = _require_str(args, "profile_path")
    if not raw_prof:
        return _text_result({"ok": False, "error": "profile_path is required"}, is_error=True)
    prof_path = Path(raw_prof).expanduser().resolve()
    if not prof_path.is_file():
        return _text_result(
            {"ok": False, "error": "profile_path does not exist or is not a file"},
            is_error=True,
        )

    raw_tpl = _require_str(args, "template_path")
    tpl_path: Optional[Path] = None
    if raw_tpl is not None:
        tpl_path = Path(raw_tpl).expanduser().resolve()
        if not tpl_path.is_file():
            return _text_result(
                {"ok": False, "error": "template_path does not exist or is not a file"},
                is_error=True,
            )

    try:
        profile = load_mapping_profile(prof_path)
        headers = None
        if tpl_path is not None:
            inspection = inspect_csv_template(
                tpl_path,
                encoding=profile.encoding,
                delimiter=profile.delimiter,
                header_row_index=profile.header_row_index,
            )
            headers = inspection.headers
        result = validate_mapping_profile(profile, template_headers=headers)
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    result["profile_name"] = profile.profile_name
    result["template_version"] = profile.template_version
    result["template_checked"] = tpl_path is not None
    return _text_result(result, is_error=not result["ok"])


def _call_export_mapped_template_csv(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_in = _require_str(args, "input_path")
    raw_prof = _require_str(args, "profile_path")
    raw_out = _require_str(args, "output_path")
    raw_tpl = _require_str(args, "template_path")
    dry_run = bool(args.get("dry_run", False))

    if not raw_in or not raw_prof:
        return _text_result(
            {"ok": False, "error": "input_path and profile_path are required"},
            is_error=True,
        )
    if not dry_run and not raw_out:
        return _text_result(
            {"ok": False, "error": "output_path is required when dry_run is false"},
            is_error=True,
        )

    in_path = Path(raw_in).expanduser().resolve()
    prof_path = Path(raw_prof).expanduser().resolve()
    out_path = Path(raw_out).expanduser().resolve() if raw_out else None
    tpl_path = Path(raw_tpl).expanduser().resolve() if raw_tpl else None

    if not dry_run and out_path is not None:
        protected = [in_path, prof_path]
        if tpl_path is not None:
            protected.append(tpl_path)
        try:
            check_overwrite_protection(out_path, protected)
        except ValueError as exc:
            return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    if not in_path.is_file():
        return _text_result({"ok": False, "error": "input_path does not exist or is not a file"}, is_error=True)
    if not prof_path.is_file():
        return _text_result({"ok": False, "error": "profile_path does not exist or is not a file"}, is_error=True)
    if tpl_path is not None and not tpl_path.is_file():
        return _text_result({"ok": False, "error": "template_path does not exist or is not a file"}, is_error=True)

    period = _require_str(args, "period")
    try:
        profile = load_mapping_profile(prof_path)
        report = validate_csv(in_path, period=period)
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    summary = serialize_validation_report(report, anonymize=True)
    if report.error_count > 0:
        summary["exported"] = False
        summary["dry_run"] = dry_run
        summary["reason"] = "Validation errors present; mapped CSV was not written."
        return _text_result(summary, is_error=True)

    try:
        mapping_res = map_to_template_csv(
            report,
            profile,
            out_path,
            template_path=tpl_path,
            dry_run=dry_run,
        )
    except TemplateMappingError as exc:
        summary["ok"] = False
        summary["exported"] = False
        summary["dry_run"] = dry_run
        summary["error"] = str(exc)
        if exc.details:
            summary["mapping_validation"] = exc.details
        return _text_result(summary, is_error=True)
    except Exception as exc:
        summary["ok"] = False
        summary["exported"] = False
        summary["dry_run"] = dry_run
        summary["error"] = str(exc)
        return _text_result(summary, is_error=True)

    summary["exported"] = not dry_run
    summary["dry_run"] = dry_run
    if mapping_res.output_path is not None:
        summary["output_path"] = mapping_res.output_path
    summary["mapping"] = serialize_mapping_result(mapping_res)
    return _text_result(summary)


def _call_list_employer_guides(_args: Dict[str, Any]) -> Dict[str, Any]:
    guides = list_employer_guides()
    return _text_result({"ok": True, "count": len(guides), "guides": guides})


def _call_get_employer_guide(args: Dict[str, Any]) -> Dict[str, Any]:
    guide_id = _require_str(args, "guide_id")
    if not guide_id:
        return _text_result({"ok": False, "error": "guide_id is required"}, is_error=True)
    guide = get_employer_guide(guide_id)
    if guide is None:
        return _text_result(
            {
                "ok": False,
                "error": f"Unknown guide_id: '{guide_id}'",
                "available_guide_ids": [g.guide_id for g in get_all_guides()],
            },
            is_error=True,
        )
    return _text_result({"ok": True, **guide})


def _call_search_employer_knowledge(args: Dict[str, Any]) -> Dict[str, Any]:
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        return _text_result({"ok": False, "error": "query is required"}, is_error=True)
    limit = args.get("limit", 3)
    try:
        limit_int = _validate_positive_int(limit, "limit")
    except ValueError as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)
    return _text_result(search_employer_knowledge(query, limit=min(limit_int, 10)))


def _call_get_portal_entry_guide(args: Dict[str, Any]) -> Dict[str, Any]:
    scenario = str(args.get("scenario", "monthly_contribution") or "monthly_contribution").strip().lower()
    try:
        payload = build_portal_entry_guide(
            scenario=scenario,
            relevant_income_hkd=args.get("relevant_income_hkd"),
            regime=str(args.get("regime", "regular_monthly") or "regular_monthly"),
            is_new_hire=bool(args.get("is_new_hire", False)),
            start_date=_require_str(args, "start_date"),
            period=_require_str(args, "period"),
            wage_period_days=args.get("wage_period_days"),
            working_days=args.get("working_days", 1),
            termination_date=_require_str(args, "termination_date"),
            as_of_date=_require_str(args, "as_of_date"),
            age=args.get("age"),
            employee_category=str(args.get("employee_category", "regular") or "regular"),
            scheme_type=str(args.get("scheme_type", "master_trust") or "master_trust"),
            is_domestic_helper=bool(args.get("is_domestic_helper", False)),
            expected_duration_days=args.get("expected_duration_days"),
            er_voluntary_hkd=args.get("er_voluntary_hkd"),
            er_voluntary_rate_pct=args.get("er_voluntary_rate_pct"),
            ee_voluntary_hkd=args.get("ee_voluntary_hkd"),
            ee_voluntary_rate_pct=args.get("ee_voluntary_rate_pct"),
            payment_date=_require_str(args, "payment_date"),
            income_breakdown=args.get("income_breakdown") if isinstance(args.get("income_breakdown"), dict) else None,
            overseas_visa_months=args.get("overseas_visa_months"),
            has_overseas_retirement_scheme=bool(args.get("has_overseas_retirement_scheme", False)),
        )
    except ValueError as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)
    return _text_result(payload)


_TOOL_HANDLERS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "calculate_mpf": _call_calculate_mpf,
    "check_new_hire_enrolment": _call_check_new_hire_enrolment,
    "check_employee_termination": _call_check_employee_termination,
    "get_portal_entry_guide": _call_get_portal_entry_guide,
    "validate_payroll_csv": _call_validate_payroll_csv,
    "export_normalized_payroll_csv": _call_export_normalized_csv,
    "inspect_template_headers": _call_inspect_template_headers,
    "draft_mapping_profile": _call_draft_mapping_profile,
    "validate_mapping_profile": _call_validate_mapping_profile,
    "export_mapped_template_csv": _call_export_mapped_template_csv,
    "list_employer_guides": _call_list_employer_guides,
    "get_employer_guide": _call_get_employer_guide,
    "search_employer_knowledge": _call_search_employer_knowledge,
}


def handle_request(
    req: Any,
    *,
    allowed_tools: Optional[Collection[str]] = None,
    server_name: str = SERVER_NAME,
) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 request dict; return response dict or None for notifications.

    When allowed_tools is provided (e.g. for the Zero-PII Remote HTTP server), tools/list
    exposes only those tools and tools/call strictly rejects any tool outside the allowlist.
    """
    if not isinstance(req, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request"},
        }

    req_id = req.get("id")
    if req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
        if req_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request"},
        }

    if req_id is None:
        return None

    method = req["method"]
    params = req.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": "Invalid params: expected object"},
        }

    if method == "initialize":
        requested_ver = params.get("protocolVersion")
        negotiated = (
            requested_ver
            if isinstance(requested_ver, str) and requested_ver in SUPPORTED_PROTOCOL_VERSIONS
            else DEFAULT_PROTOCOL_VERSION
        )
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": negotiated,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": server_name, "version": SERVER_VERSION},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": g.uri,
                        "name": f"{g.title_en} / {g.title_zh_hant}",
                        "description": g.summary,
                        "mimeType": "text/markdown",
                    }
                    for g in get_all_guides()
                ]
            },
        }

    if method == "resources/read":
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri.strip():
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: uri is required"},
            }
        guide = get_guide_by_uri(uri.strip())
        if guide is None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {
                        "uri": guide.uri,
                        "mimeType": "text/markdown",
                        "text": guide.content_md,
                    }
                ]
            },
        }

    if method == "tools/list":
        visible_tools = (
            [t for t in TOOLS if t["name"] in allowed_tools]
            if allowed_tools is not None
            else TOOLS
        )
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": visible_tools}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments")
        if args is None:
            args = {}
        if not isinstance(name, str) or not isinstance(args, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid tools/call parameters"},
            }
        if allowed_tools is not None and name not in allowed_tools:
            if name in _TOOL_HANDLERS:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32602,
                        "message": (
                            f"Tool '{name}' is local-only for privacy (PDPO). "
                            "Use the local stdio/uvx MCP server for CSV files."
                        ),
                    },
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        handler = _TOOL_HANDLERS.get(name)
        if handler is None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": handler(args)}

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    """Run JSON-RPC 2.0 MCP server loop over stdio."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
