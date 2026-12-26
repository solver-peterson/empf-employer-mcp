"""Unified local CLI for eMPF Employer Payroll MCP (`python3 -m empf_employer`)."""

from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional

from . import __version__
from .knowledge import get_employer_guide, list_employer_guides, search_employer_knowledge
from .mapper import (
    TemplateMappingError,
    draft_mapping_profile,
    inspect_csv_template,
    load_mapping_profile,
    map_to_template_csv,
    validate_mapping_profile,
)
from .mcp_server import main as run_mcp_server
from .portal_guide import PORTAL_SCENARIOS, build_portal_entry_guide
from .remote_http import serve_remote_http
from .privacy import (
    atomic_write_text,
    check_overwrite_protection,
    serialize_mapping_result,
    serialize_template_inspection,
    serialize_validation_report,
)
from .rules import (
    SUPPORTED_REGIMES,
    calculate_mpf_by_regime,
    calculate_voluntary_contributions,
    evaluate_employee_termination,
    evaluate_late_payment_surcharge,
    evaluate_new_hire_enrolment,
    parse_hkd,
    parse_iso_date,
    parse_period,
    resolve_contribution_due_date,
)
from .validator import validate_csv, write_normalized_csv


def _emit_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _cmd_calc(args: argparse.Namespace) -> int:
    income = parse_hkd(args.income)
    if income is None or income < 0:
        _emit_json({"ok": False, "error": "--income must be a non-negative HKD decimal"})
        return 2

    start_dt = None
    if args.start_date:
        start_dt = parse_iso_date(args.start_date)
        if start_dt is None:
            _emit_json({"ok": False, "error": "--start-date must be a valid YYYY-MM-DD calendar date"})
            return 2

    if args.period:
        try:
            parse_period(args.period)
        except ValueError as exc:
            _emit_json({"ok": False, "error": str(exc)})
            return 2

    pay_dt = None
    if args.payment_date:
        pay_dt = parse_iso_date(args.payment_date)
        if pay_dt is None:
            _emit_json({"ok": False, "error": "--payment-date must be a valid YYYY-MM-DD calendar date"})
            return 2
        if not args.period:
            _emit_json({"ok": False, "error": "--period is required when --payment-date is supplied"})
            return 2

    try:
        res = calculate_mpf_by_regime(
            income,
            regime=args.regime,
            is_new_hire=args.new_hire,
            start_date=start_dt,
            period=args.period,
            wage_period_days=args.wage_period_days,
            working_days=args.working_days,
        )
        vol = calculate_voluntary_contributions(
            res.relevant_income,
            er_voluntary_hkd=args.er_voluntary,
            er_voluntary_rate_pct=args.er_voluntary_pct,
            ee_voluntary_hkd=args.ee_voluntary,
            ee_voluntary_rate_pct=args.ee_voluntary_pct,
            er_mandatory_hkd=res.employer_mandatory,
        )
    except ValueError as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    due_info = resolve_contribution_due_date(args.period, start_date=start_dt, regime=res.regime) if args.period else None
    vol_total_dec = Decimal(vol["total_voluntary_hkd"])
    late_payment = None
    if pay_dt is not None and due_info is not None:
        late_payment = evaluate_late_payment_surcharge(
            mandatory_total=res.total_mandatory,
            effective_due_date=date.fromisoformat(due_info["effective_due_date"]),
            payment_date=pay_dt,
            voluntary_total=vol_total_dec,
        )

    out = {
        "ok": True,
        "regime": res.regime,
        "relevant_income_hkd": f"{res.relevant_income:.2f}",
        "band": res.band,
        "employer_mandatory_hkd": f"{res.employer_mandatory:.2f}",
        "employee_mandatory_hkd": f"{res.employee_mandatory:.2f}",
        "total_mandatory_hkd": f"{res.total_mandatory:.2f}",
        "employer_voluntary_hkd": vol["employer_voluntary_hkd"],
        "employee_voluntary_hkd": vol["employee_voluntary_hkd"],
        "total_voluntary_hkd": vol["total_voluntary_hkd"],
        "grand_total_hkd": f"{(res.total_mandatory + vol_total_dec):.2f}",
        "exceeds_15pct_tax_deduction_cap": vol["exceeds_15pct_tax_deduction_cap"],
        "contribution_due_date": due_info["effective_due_date"] if due_info else None,
        "standard_period_due_date": due_info["standard_effective_due_date"] if due_info else None,
        "is_first_contribution_grace": bool(due_info["is_first_contribution_grace"]) if due_info else False,
        "late_payment": late_payment,
        "statutory_basis_as_of": res.statutory_basis_as_of,
        "official_sources": list(res.official_sources),
        "notes": list(res.notes),
    }
    if res.holiday is not None:
        out["holiday_evaluation"] = {
            "start_date": res.holiday.start_date.isoformat(),
            "day_30_date": res.holiday.day_30_date.isoformat(),
            "first_calendar_ee_period": res.holiday.first_calendar_ee_period,
            "period": res.holiday.period,
            "ee_exempt_for_calendar_period": res.holiday.ee_exempt_for_calendar_period,
        }
    _emit_json(out)
    return 0


def _cmd_enrol_check(args: argparse.Namespace) -> int:
    start_dt = parse_iso_date(args.start_date)
    if start_dt is None:
        _emit_json({"ok": False, "error": "--start-date must be a valid YYYY-MM-DD date"})
        return 2
    as_of_dt = None
    if args.as_of_date:
        as_of_dt = parse_iso_date(args.as_of_date)
        if as_of_dt is None:
            _emit_json({"ok": False, "error": "--as-of-date must be a valid YYYY-MM-DD date"})
            return 2
    try:
        ev = evaluate_new_hire_enrolment(
            start_dt,
            age=args.age,
            as_of_date=as_of_dt,
            period=args.period,
            employee_category=args.category,
            scheme_type=args.scheme_type,
            is_domestic_helper=args.domestic_helper,
            expected_duration_days=args.duration_days,
            overseas_visa_months=args.overseas_visa_months,
            has_overseas_retirement_scheme=args.overseas_retirement_scheme,
        )
    except ValueError as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    out = {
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
    }
    _emit_json(out)
    return 0


def _cmd_termination_check(args: argparse.Namespace) -> int:
    start_dt = parse_iso_date(args.start_date)
    term_dt = parse_iso_date(args.termination_date)
    if start_dt is None or term_dt is None:
        _emit_json({"ok": False, "error": "--start-date and --termination-date must be valid YYYY-MM-DD dates"})
        return 2
    try:
        ev = evaluate_employee_termination(
            start_dt,
            term_dt,
            scheme_type=args.scheme_type,
            employee_category=args.category,
        )
    except ValueError as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    _emit_json(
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
        }
    )
    return 0


def _cmd_portal_guide(args: argparse.Namespace) -> int:
    try:
        payload = build_portal_entry_guide(
            scenario=args.scenario,
            relevant_income_hkd=args.income,
            regime=args.regime,
            is_new_hire=args.new_hire,
            start_date=args.start_date,
            period=args.period,
            wage_period_days=args.wage_period_days,
            working_days=args.working_days,
            termination_date=args.termination_date,
            as_of_date=args.as_of_date,
            age=args.age,
            employee_category=args.category,
            scheme_type=args.scheme_type,
            is_domestic_helper=args.domestic_helper,
            expected_duration_days=args.duration_days,
            er_voluntary_hkd=args.er_voluntary,
            er_voluntary_rate_pct=args.er_voluntary_pct,
            ee_voluntary_hkd=args.ee_voluntary,
            ee_voluntary_rate_pct=args.ee_voluntary_pct,
            payment_date=args.payment_date,
            overseas_visa_months=args.overseas_visa_months,
            has_overseas_retirement_scheme=args.overseas_retirement_scheme,
        )
    except ValueError as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2
    _emit_json(payload)
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    in_path = Path(args.input).expanduser().resolve()
    out_path = Path(args.emit_normalized).expanduser().resolve() if args.emit_normalized else None
    if out_path is not None:
        try:
            check_overwrite_protection(out_path, [in_path])
        except ValueError as exc:
            _emit_json({"ok": False, "error": str(exc)})
            return 2

    try:
        report = validate_csv(in_path, period=args.period)
    except Exception as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    # CLI defaults to anonymized summary unless --show-row-messages is explicitly passed
    anonymize = True if args.anonymize_summary or not args.show_row_messages else False
    summary = serialize_validation_report(report, anonymize=anonymize)

    if out_path is not None:
        if report.error_count == 0:
            written = write_normalized_csv(report, out_path)
            summary["exported"] = True
            summary["output_path"] = str(written)
        else:
            summary["exported"] = False
            summary["reason"] = "Validation errors present; normalized CSV was not written."

    _emit_json(summary)
    return 0 if report.error_count == 0 else 1


def _cmd_inspect_template(args: argparse.Namespace) -> int:
    tpl_path = Path(args.template).expanduser().resolve()
    if not tpl_path.is_file():
        _emit_json({"ok": False, "error": "template file does not exist"})
        return 2
    try:
        info = inspect_csv_template(
            tpl_path,
            encoding=args.encoding,
            delimiter=args.delimiter,
            header_row_index=args.header_row,
        )
    except Exception as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    _emit_json(serialize_template_inspection(info))
    return 0


def _cmd_draft_profile(args: argparse.Namespace) -> int:
    tpl_path = Path(args.template).expanduser().resolve()
    if not tpl_path.is_file():
        _emit_json({"ok": False, "error": "template file does not exist"})
        return 2

    out_path = Path(args.output).expanduser().resolve() if args.output else None
    if out_path is not None:
        try:
            check_overwrite_protection(out_path, [tpl_path])
        except ValueError as exc:
            _emit_json({"ok": False, "error": str(exc)})
            return 2

    try:
        draft = draft_mapping_profile(
            tpl_path,
            profile_name=args.name,
            template_version=args.template_version,
            encoding=args.encoding,
            delimiter=args.delimiter,
            header_row_index=args.header_row,
        )
    except Exception as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    if out_path is not None:
        written = atomic_write_text(
            out_path,
            json.dumps(draft["profile_draft"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        draft["saved"] = True
        draft["output_profile_path"] = str(written)
    else:
        draft["saved"] = False

    _emit_json(draft)
    return 0


def _cmd_validate_profile(args: argparse.Namespace) -> int:
    prof_path = Path(args.profile).expanduser().resolve()
    if not prof_path.is_file():
        _emit_json({"ok": False, "error": "profile file does not exist"})
        return 2
    tpl_path = Path(args.template).expanduser().resolve() if args.template else None
    if tpl_path is not None and not tpl_path.is_file():
        _emit_json({"ok": False, "error": "template file does not exist"})
        return 2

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
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    result["profile_name"] = profile.profile_name
    result["template_version"] = profile.template_version
    result["template_checked"] = tpl_path is not None
    _emit_json(result)
    return 0 if result["ok"] else 1


def _cmd_map(args: argparse.Namespace) -> int:
    in_path = Path(args.input).expanduser().resolve()
    prof_path = Path(args.profile).expanduser().resolve()
    out_path = Path(args.output).expanduser().resolve() if args.output else None
    tpl_path = Path(args.template).expanduser().resolve() if args.template else None

    if not args.dry_run and out_path is None:
        _emit_json({"ok": False, "error": "--output is required unless --dry-run is set"})
        return 2

    if not args.dry_run and out_path is not None:
        protected = [in_path, prof_path]
        if tpl_path is not None:
            protected.append(tpl_path)
        try:
            check_overwrite_protection(out_path, protected)
        except ValueError as exc:
            _emit_json({"ok": False, "error": str(exc)})
            return 2

    try:
        profile = load_mapping_profile(prof_path)
        report = validate_csv(in_path, period=args.period)
    except Exception as exc:
        _emit_json({"ok": False, "error": str(exc)})
        return 2

    summary = serialize_validation_report(report, anonymize=True)
    if report.error_count > 0:
        summary["exported"] = False
        summary["dry_run"] = args.dry_run
        summary["reason"] = "Validation errors present; mapped CSV was not written."
        _emit_json(summary)
        return 1

    try:
        res = map_to_template_csv(
            report,
            profile,
            out_path,
            template_path=tpl_path,
            dry_run=args.dry_run,
        )
    except TemplateMappingError as exc:
        summary["ok"] = False
        summary["exported"] = False
        summary["dry_run"] = args.dry_run
        summary["error"] = str(exc)
        if exc.details:
            summary["mapping_validation"] = exc.details
        _emit_json(summary)
        return 2
    except Exception as exc:
        summary["ok"] = False
        summary["exported"] = False
        summary["dry_run"] = args.dry_run
        summary["error"] = str(exc)
        _emit_json(summary)
        return 2

    summary["exported"] = not args.dry_run
    summary["dry_run"] = args.dry_run
    if res.output_path is not None:
        summary["output_path"] = res.output_path
    summary["mapping"] = serialize_mapping_result(res)
    _emit_json(summary)
    return 0


def _cmd_guides(args: argparse.Namespace) -> int:
    if args.id:
        guide = get_employer_guide(args.id)
        if guide is None:
            _emit_json({"ok": False, "error": f"Unknown guide_id: '{args.id}'"})
            return 2
        _emit_json({"ok": True, **guide})
        return 0
    guides = list_employer_guides()
    _emit_json({"ok": True, "count": len(guides), "guides": guides})
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    _emit_json(search_employer_knowledge(args.query, limit=args.limit))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="empf-employer",
        description="Local-first, zero-dependency Hong Kong MPF employer lifecycle toolkit & MCP server.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_calc = sub.add_parser("calc", help="Calculate statutory HK MPF across supported regimes.")
    p_calc.add_argument("--income", required=True, help="Relevant income in HKD.")
    p_calc.add_argument(
        "--regime",
        default="regular_monthly",
        choices=sorted(SUPPORTED_REGIMES),
        help="Calculation regime (default: regular_monthly).",
    )
    p_calc.add_argument("--new-hire", action="store_true", help="Include 30-day holiday reminder.")
    p_calc.add_argument("--start-date", help="Optional YYYY-MM-DD employment start date.")
    p_calc.add_argument("--period", help="Optional YYYY-MM contribution period.")
    p_calc.add_argument("--wage-period-days", type=int, help="Wage period days (for regular_non_monthly).")
    p_calc.add_argument("--working-days", type=int, default=1, help="Working days (for casual_industry).")
    p_calc.add_argument("--er-voluntary", help="Optional fixed employer voluntary contribution (HKD).")
    p_calc.add_argument("--er-voluntary-pct", help="Optional employer voluntary contribution rate (%%).")
    p_calc.add_argument("--ee-voluntary", help="Optional fixed employee voluntary contribution (HKD).")
    p_calc.add_argument("--ee-voluntary-pct", help="Optional employee voluntary contribution rate (%%).")
    p_calc.add_argument("--payment-date", help="Optional actual/planned payment date (YYYY-MM-DD) for 5%% surcharge check.")
    p_calc.set_defaults(func=_cmd_calc)

    p_enrol = sub.add_parser("enrol-check", help="Check new-hire MPF eligibility, 60-day deadline & regime.")
    p_enrol.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD).")
    p_enrol.add_argument("--age", type=int, help="Optional employee age.")
    p_enrol.add_argument("--as-of-date", help="Optional reference date (YYYY-MM-DD).")
    p_enrol.add_argument("--period", help="Optional YYYY-MM period for holiday check.")
    p_enrol.add_argument("--category", default="regular", choices=["regular", "casual", "self_employed"])
    p_enrol.add_argument("--scheme-type", default="master_trust", choices=["master_trust", "industry_scheme", "orso"])
    p_enrol.add_argument("--domestic-helper", action="store_true")
    p_enrol.add_argument("--duration-days", type=int, help="Optional expected continuous calendar days.")
    p_enrol.add_argument("--overseas-visa-months", type=int, help="Optional Immigration visa permitted stay in months.")
    p_enrol.add_argument("--overseas-retirement-scheme", action="store_true")
    p_enrol.set_defaults(func=_cmd_enrol_check)

    p_term = sub.add_parser("termination-check", help="Check termination reporting deadline & 2025-05-01 offsetting.")
    p_term.add_argument("--start-date", required=True, help="Employment start date (YYYY-MM-DD).")
    p_term.add_argument("--termination-date", required=True, help="Last date of employment (YYYY-MM-DD).")
    p_term.add_argument("--scheme-type", default="master_trust", choices=["master_trust", "industry_scheme", "orso"])
    p_term.add_argument("--category", default="regular", choices=["regular", "casual"])
    p_term.set_defaults(func=_cmd_termination_check)

    p_pg = sub.add_parser(
        "portal-guide",
        help="Generate manual eMPF Employer Portal entry checklist with verified public paths.",
    )
    p_pg.add_argument(
        "--scenario",
        default="monthly_contribution",
        choices=sorted(PORTAL_SCENARIOS),
        help="Portal entry scenario (default: monthly_contribution).",
    )
    p_pg.add_argument("--income", help="Relevant income in HKD (for monthly_contribution).")
    p_pg.add_argument("--regime", default="regular_monthly", choices=sorted(SUPPORTED_REGIMES))
    p_pg.add_argument("--new-hire", action="store_true")
    p_pg.add_argument("--start-date", help="Start date (YYYY-MM-DD).")
    p_pg.add_argument("--period", help="Contribution period (YYYY-MM).")
    p_pg.add_argument("--wage-period-days", type=int)
    p_pg.add_argument("--working-days", type=int, default=1)
    p_pg.add_argument("--termination-date", help="Last date of employment (YYYY-MM-DD).")
    p_pg.add_argument("--as-of-date", help="Reference date (YYYY-MM-DD).")
    p_pg.add_argument("--age", type=int)
    p_pg.add_argument("--category", default="regular", choices=["regular", "casual", "self_employed"])
    p_pg.add_argument("--scheme-type", default="master_trust", choices=["master_trust", "industry_scheme", "orso"])
    p_pg.add_argument("--domestic-helper", action="store_true")
    p_pg.add_argument("--duration-days", type=int)
    p_pg.add_argument("--er-voluntary", help="Optional fixed employer voluntary contribution (HKD).")
    p_pg.add_argument("--er-voluntary-pct", help="Optional employer voluntary contribution rate (%%).")
    p_pg.add_argument("--ee-voluntary", help="Optional fixed employee voluntary contribution (HKD).")
    p_pg.add_argument("--ee-voluntary-pct", help="Optional employee voluntary contribution rate (%%).")
    p_pg.add_argument("--payment-date", help="Optional actual/planned payment date (YYYY-MM-DD) for 5%% surcharge check.")
    p_pg.add_argument("--overseas-visa-months", type=int, help="Optional Immigration visa permitted stay in months.")
    p_pg.add_argument("--overseas-retirement-scheme", action="store_true")
    p_pg.set_defaults(func=_cmd_portal_guide)

    p_val = sub.add_parser("validate", help="Validate a local monthly payroll CSV.")
    p_val.add_argument("--input", required=True, help="Path to local payroll CSV.")
    p_val.add_argument("--period", help="Contribution period in YYYY-MM format.")
    p_val.add_argument(
        "--anonymize-summary",
        action="store_true",
        help="Emit anonymized summary (default behavior; kept for explicitness).",
    )
    p_val.add_argument(
        "--show-row-messages",
        action="store_true",
        help="Include human-readable issue messages (for local terminal troubleshooting only).",
    )
    p_val.add_argument(
        "--emit-normalized",
        help="Optional output path for verified normalized CSV (refuses overwrite).",
    )
    p_val.set_defaults(func=_cmd_validate)

    p_insp = sub.add_parser("inspect-template", help="Read ONLY the header row of a blank CSV template.")
    p_insp.add_argument("--template", required=True, help="Path to blank template CSV.")
    p_insp.add_argument("--encoding", default="utf-8-sig", help="CSV encoding (default: utf-8-sig).")
    p_insp.add_argument("--delimiter", default=",", help="Single-character delimiter (default: ',').")
    p_insp.add_argument("--header-row", type=int, default=1, help="1-indexed header row (default: 1).")
    p_insp.set_defaults(func=_cmd_inspect_template)

    p_draft = sub.add_parser("draft-profile", help="Generate a mapping profile JSON draft from a blank CSV template.")
    p_draft.add_argument("--template", required=True, help="Path to blank template CSV.")
    p_draft.add_argument("--name", default="local-custom-template", help="Profile name.")
    p_draft.add_argument("--template-version", default="custom", help="Template version label.")
    p_draft.add_argument("--encoding", default="utf-8-sig", help="CSV encoding (default: utf-8-sig).")
    p_draft.add_argument("--delimiter", default=",", help="Single-character delimiter (default: ',').")
    p_draft.add_argument("--header-row", type=int, default=1, help="1-indexed header row (default: 1).")
    p_draft.add_argument("--output", help="Optional path to save the JSON profile draft locally.")
    p_draft.set_defaults(func=_cmd_draft_profile)

    p_vprof = sub.add_parser("validate-profile", help="Validate a local mapping profile JSON.")
    p_vprof.add_argument("--profile", required=True, help="Path to mapping profile JSON.")
    p_vprof.add_argument("--template", help="Optional blank template CSV to verify header alignment.")
    p_vprof.set_defaults(func=_cmd_validate_profile)

    p_map = sub.add_parser("map", help="Validate payroll CSV and map into a target CSV template layout.")
    p_map.add_argument("--input", required=True, help="Path to source payroll CSV.")
    p_map.add_argument("--profile", required=True, help="Path to local mapping profile JSON.")
    p_map.add_argument("--output", help="Destination path for mapped CSV (required unless --dry-run).")
    p_map.add_argument("--template", help="Optional blank template CSV to enforce exact header order.")
    p_map.add_argument("--period", help="Optional contribution period in YYYY-MM format.")
    p_map.add_argument("--dry-run", action="store_true", help="Validate and simulate mapping without writing.")
    p_map.set_defaults(func=_cmd_map)

    p_guides = sub.add_parser("guides", help="List or read offline Hong Kong MPF/eMPF employer guides.")
    p_guides.add_argument("--id", help="Optional guide_id to print full markdown content.")
    p_guides.set_defaults(func=_cmd_guides)

    p_ask = sub.add_parser("ask", help="Search the offline HK MPF/eMPF employer knowledge base.")
    p_ask.add_argument("query", help="Employer/HR question or keywords (EN / 繁中 / 简中 / Cantonese).")
    p_ask.add_argument("--limit", type=int, default=3, help="Max results (default: 3).")
    p_ask.set_defaults(func=_cmd_ask)

    p_mcp = sub.add_parser("mcp", help="Start the zero-dependency JSON-RPC 2.0 stdio MCP server (all 13 tools).")
    p_mcp.set_defaults(func=lambda _args: run_mcp_server())

    p_http = sub.add_parser(
        "serve-http",
        help="Start the Zero-PII Streamable HTTP Remote MCP server (7 stateless tools + 12 resources + web cockpit).",
    )
    p_http.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1).")
    p_http.add_argument(
        "--port",
        type=int,
        default=None,
        help="Bind port (default: $PORT env var or 8890).",
    )
    p_http.set_defaults(func=lambda a: serve_remote_http(host=a.host, port=a.port))

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
