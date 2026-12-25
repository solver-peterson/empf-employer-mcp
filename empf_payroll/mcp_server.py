"""Zero-dependency MCP server (JSON-RPC 2.0 over stdio) for eMPF Employer Payroll MCP.

Security & privacy invariants:
  - 100% local execution; zero network calls; never touches portal.empf.org.hk.
  - Default tool output is strictly anonymized via allowlist serialization
    (zero employee_ref, zero HKID, zero salaries, zero static column values).
  - Template header inspection never reads or returns data rows.
  - Refuses to overwrite input CSVs, mapping profiles, or source templates.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import __version__
from .knowledge import (
    GUIDES,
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
from .privacy import (
    atomic_write_text,
    check_overwrite_protection,
    serialize_mapping_result,
    serialize_template_inspection,
    serialize_validation_report,
)
from .rules import calculate_monthly_mandatory, parse_hkd, parse_iso_date, parse_period
from .validator import validate_csv, write_normalized_csv

SERVER_NAME = "empf-employer-payroll-mcp"
SERVER_VERSION = __version__
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = frozenset({"2024-11-05", "2025-03-26", "2025-06-18"})

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "calculate_mpf",
        "description": (
            "Calculate statutory Hong Kong MPF mandatory contributions (ERMC/EEMC) for a "
            "monthly-paid regular employee using exact Decimal math. Optionally evaluates "
            "the 30-day new-hire contribution holiday when start_date and period are given."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "relevant_income_hkd": {
                    "type": "string",
                    "description": "Monthly relevant income in HKD (e.g. '18000' or '45000.50').",
                },
                "is_new_hire": {
                    "type": "boolean",
                    "description": "Optional. Includes a 30-day contribution holiday reminder.",
                    "default": False,
                },
                "start_date": {
                    "type": "string",
                    "description": "Optional employment start date (YYYY-MM-DD) for calendar-month holiday check.",
                },
                "period": {
                    "type": "string",
                    "description": "Optional contribution period (YYYY-MM) paired with start_date.",
                },
            },
            "required": ["relevant_income_hkd"],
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
                "encoding": {
                    "type": "string",
                    "description": "Optional encoding (default 'utf-8-sig').",
                    "default": "utf-8-sig",
                },
                "delimiter": {
                    "type": "string",
                    "description": "Optional single-character CSV delimiter (default ',').",
                    "default": ",",
                },
                "header_row_index": {
                    "type": "integer",
                    "description": "Optional 1-indexed header row number (default 1).",
                    "default": 1,
                    "minimum": 1,
                },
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
                "template_path": {
                    "type": "string",
                    "description": "Path to the local blank CSV template.",
                },
                "profile_name": {
                    "type": "string",
                    "description": "Name for the drafted profile.",
                    "default": "local-custom-template",
                },
                "template_version": {
                    "type": "string",
                    "description": "Template version label (e.g. 'simplified-v1.5.1-local').",
                    "default": "custom",
                },
                "encoding": {
                    "type": "string",
                    "default": "utf-8-sig",
                },
                "delimiter": {
                    "type": "string",
                    "default": ",",
                },
                "header_row_index": {
                    "type": "integer",
                    "default": 1,
                    "minimum": 1,
                },
                "output_profile_path": {
                    "type": "string",
                    "description": "Optional local path to save the JSON profile draft (keep outside Git).",
                },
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
                "profile_path": {
                    "type": "string",
                    "description": "Path to the local mapping profile JSON.",
                },
                "template_path": {
                    "type": "string",
                    "description": "Optional path to the blank target CSV template.",
                },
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
                "input_path": {
                    "type": "string",
                    "description": "Path to the local source payroll CSV.",
                },
                "profile_path": {
                    "type": "string",
                    "description": "Path to the local mapping profile JSON.",
                },
                "output_path": {
                    "type": "string",
                    "description": "Destination path for the mapped CSV (required when dry_run is false).",
                },
                "template_path": {
                    "type": "string",
                    "description": "Optional path to the blank target CSV template.",
                },
                "period": {
                    "type": "string",
                    "description": "Optional contribution period in YYYY-MM format.",
                },
                "dry_run": {
                    "type": "boolean",
                    "description": "When true, validates and simulates mapping without writing any file.",
                    "default": False,
                },
            },
            "required": ["input_path", "profile_path"],
        },
    },
    {
        "name": "list_employer_guides",
        "description": (
            "List all offline Hong Kong MPF & eMPF employer/HR guides in the built-in "
            "knowledge base (who must contribute, exemptions, $7,100/$30,000 bands, "
            "60-day enrolment, 30-day holiday, contribution day, terminations, bulk upload workflow, error codes)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_employer_guide",
        "description": (
            "Read a full offline Hong Kong MPF / eMPF employer guide by guide_id "
            "(e.g. 'who-must-contribute', 'income-thresholds', 'new-hire-60-and-30-days', "
            "'contribution-day-and-surcharge', 'termination-checklist', 'empf-bulk-upload-workflow', 'error-codes-and-privacy')."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "guide_id": {
                    "type": "string",
                    "description": "Guide identifier returned by list_employer_guides.",
                },
            },
            "required": ["guide_id"],
        },
    },
    {
        "name": "search_employer_knowledge",
        "description": (
            "Search the offline Hong Kong MPF & eMPF employer/HR knowledge base in English, "
            "Traditional Chinese, Simplified Chinese, or everyday Cantonese payroll terms "
            "(e.g. '幾時要供', '唔使供', '免供期', '60日', '7100', '10號', '遲交', '離職')."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Question or keywords from an employer or HR user.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of matching guides to return (default 3).",
                    "default": 3,
                    "minimum": 1,
                    "maximum": 10,
                },
            },
            "required": ["query"],
        },
    },
]


def _text_result(payload: Dict[str, Any], *, is_error: bool = False) -> Dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }
        ],
        "isError": is_error,
    }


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
    income = parse_hkd(args.get("relevant_income_hkd"))
    if income is None or income < 0:
        return _text_result(
            {"ok": False, "error": "relevant_income_hkd must be a non-negative HKD decimal"},
            is_error=True,
        )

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

    result = calculate_monthly_mandatory(
        income,
        is_new_hire=bool(args.get("is_new_hire", False)),
        start_date=start_dt,
        period=period,
    )
    payload: Dict[str, Any] = {
        "ok": True,
        "relevant_income_hkd": f"{result.relevant_income:.2f}",
        "band": result.band,
        "employer_mandatory_hkd": f"{result.employer_mandatory:.2f}",
        "employee_mandatory_hkd": f"{result.employee_mandatory:.2f}",
        "total_mandatory_hkd": f"{result.total_mandatory:.2f}",
        "notes": list(result.notes),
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
                "available_guide_ids": [g.guide_id for g in GUIDES],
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


_TOOL_HANDLERS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "calculate_mpf": _call_calculate_mpf,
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


def handle_request(req: Any) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 request dict; return response dict or None for notifications."""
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

    # Notifications (no id) require no response.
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
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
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
                    for g in GUIDES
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
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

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
