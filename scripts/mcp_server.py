#!/usr/bin/env python3
"""
mcp_server.py — Zero-dependency MCP server (JSON-RPC 2.0 over stdio) for eMPF Employer Payroll MCP.

Reuses scripts/mpf_validator.py locally so:
  - Raw employee payroll CSVs stay on the user's machine.
  - Default tool output is anonymized (zero employee_ref, zero HKID, zero individual salaries).
  - Read-only / local file preparation only — NEVER submits anything to portal.empf.org.hk.

Works directly with Python 3.9+ stdlib (`python3 scripts/mcp_server.py`) in any MCP client
(Claude Desktop, Cursor, OpenCode, Codex, Antigravity).
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from mpf_validator import (  # noqa: E402
    MAX_MANDATORY_CONTRIBUTION,
    MAX_RELEVANT_INCOME,
    MIN_RELEVANT_INCOME,
    calculate_monthly_mandatory,
    round_hkd,
    validate_csv,
    write_normalized_csv,
)

SERVER_NAME = "empf-employer-payroll-mcp"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOL_VERSION = "2024-11-05"

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "calculate_mpf",
        "description": (
            "Calculate statutory Hong Kong MPF mandatory contributions (ERMC/EEMC) "
            "for a standard monthly-paid regular employee using exact Decimal math. "
            "Does not store or transmit any data."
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
                    "description": "Optional. When true, includes a 30-day contribution holiday reminder.",
                    "default": False,
                },
            },
            "required": ["relevant_income_hkd"],
        },
    },
    {
        "name": "validate_payroll_csv",
        "description": (
            "Validate a local monthly payroll CSV file against Hong Kong MPF statutory rules. "
            "Runs locally and returns an anonymized summary by default (zero employee IDs or salaries)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Absolute or home-relative path to the local payroll CSV.",
                },
                "period": {
                    "type": "string",
                    "description": "Optional contribution period in YYYY-MM format (e.g. '2026-12').",
                },
                "anonymize_summary": {
                    "type": "boolean",
                    "description": "Keep true to prevent employee references and row-level details from entering AI context.",
                    "default": True,
                },
            },
            "required": ["input_path"],
        },
    },
    {
        "name": "export_normalized_payroll_csv",
        "description": (
            "Validate a local payroll CSV and, only when error_count == 0, write a checked "
            "intermediate CSV to output_path for manual mapping into the official eMPF template. "
            "Refuses to overwrite input_path and returns only the anonymized summary."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Path to the source payroll CSV.",
                },
                "output_path": {
                    "type": "string",
                    "description": "Destination path for the checked intermediate CSV (must differ from input_path).",
                },
                "period": {
                    "type": "string",
                    "description": "Optional contribution period in YYYY-MM format.",
                },
            },
            "required": ["input_path", "output_path"],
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


def _call_calculate_mpf(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_income = str(args.get("relevant_income_hkd", "")).strip().replace(",", "").replace("$", "")
    try:
        income = round_hkd(Decimal(raw_income))
    except InvalidOperation:
        return _text_result({"ok": False, "error": "relevant_income_hkd must be a valid decimal number"}, is_error=True)
    if income < Decimal("0"):
        return _text_result({"ok": False, "error": "relevant_income_hkd must be >= 0"}, is_error=True)

    er, ee = calculate_monthly_mandatory(income)
    if income < MIN_RELEVANT_INCOME:
        band = "below_min_threshold"
    elif income > MAX_RELEVANT_INCOME:
        band = "capped_above_max_threshold"
    else:
        band = "standard_5_percent"

    notes: List[str] = [
        f"Monthly statutory thresholds: min HK${MIN_RELEVANT_INCOME}, max HK${MAX_RELEVANT_INCOME}, cap HK${MAX_MANDATORY_CONTRIBUTION}."
    ]
    if bool(args.get("is_new_hire", False)):
        notes.append(
            "New regular employee: verify the 30-day employee mandatory contribution holiday manually (employer contributes from Day 1)."
        )

    return _text_result(
        {
            "ok": True,
            "relevant_income_hkd": f"{income:.2f}",
            "band": band,
            "employer_mandatory_hkd": f"{er:.2f}",
            "employee_mandatory_hkd": f"{ee:.2f}",
            "total_mandatory_hkd": f"{er + ee:.2f}",
            "notes": notes,
        }
    )


def _call_validate_payroll_csv(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_path = args.get("input_path")
    if not raw_path or not isinstance(raw_path, str):
        return _text_result({"ok": False, "error": "input_path is required"}, is_error=True)
    period: Optional[str] = args.get("period") or None
    anonymize = bool(args.get("anonymize_summary", True))

    in_path = Path(raw_path).expanduser().resolve()
    if not in_path.is_file():
        return _text_result({"ok": False, "error": "input_path does not exist or is not a file"}, is_error=True)

    try:
        report = validate_csv(in_path, period=period)
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    return _text_result(report.to_summary_dict(anonymize=anonymize))


def _call_export_normalized_csv(args: Dict[str, Any]) -> Dict[str, Any]:
    raw_in = args.get("input_path")
    raw_out = args.get("output_path")
    if not raw_in or not isinstance(raw_in, str) or not raw_out or not isinstance(raw_out, str):
        return _text_result({"ok": False, "error": "input_path and output_path are required"}, is_error=True)

    in_path = Path(raw_in).expanduser().resolve()
    out_path = Path(raw_out).expanduser().resolve()
    if in_path == out_path:
        return _text_result({"ok": False, "error": "Refusing to overwrite input_path"}, is_error=True)
    if not in_path.is_file():
        return _text_result({"ok": False, "error": "input_path does not exist or is not a file"}, is_error=True)

    period: Optional[str] = args.get("period") or None
    try:
        report = validate_csv(in_path, period=period)
    except Exception as exc:
        return _text_result({"ok": False, "error": str(exc)}, is_error=True)

    summary = report.to_summary_dict(anonymize=True)
    if report.error_count > 0:
        summary["exported"] = False
        summary["reason"] = "Validation errors present; normalized CSV was not written."
        return _text_result(summary, is_error=True)

    write_normalized_csv(report, out_path)
    summary["exported"] = True
    summary["output_path"] = str(out_path)
    return _text_result(summary)


def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Handle one JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    # Notifications have no id and expect no reply.
    if req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": SUPPORTED_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "calculate_mpf":
            result = _call_calculate_mpf(args)
        elif name == "validate_payroll_csv":
            result = _call_validate_payroll_csv(args)
        elif name == "export_normalized_payroll_csv":
            result = _call_export_normalized_csv(args)
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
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
