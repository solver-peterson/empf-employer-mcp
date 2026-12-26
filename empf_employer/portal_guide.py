"""Single source of truth for manual eMPF Employer Portal entry guidance.

Maps deterministic MPF calculation and lifecycle evaluation outputs to verified
public `empf.org.hk` Employer User Guide navigation paths so small Hong Kong SMEs
can manually enter each figure accurately without uploading payroll files or
relying on undocumented portal selectors / automated login.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from .rules import (
    STATUTORY_BASIS_AS_OF,
    URL_LABOUR_EASYCAL_EN,
    URL_LABOUR_EASYCAL_SC,
    URL_LABOUR_EASYCAL_TC,
    URL_OFFSETTING_SUBSIDY_TC,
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

URL_EMPF_PORTAL = "https://portal.empf.org.hk/"
URL_EMPF_HOME = "https://www.empf.org.hk/"

PORTAL_SCENARIOS = frozenset(
    {
        "monthly_contribution",
        "new_hire_enrolment",
        "employee_termination",
    }
)

# Verified public eMPF Employer User Guide navigation paths ONLY.
_PORTAL_PATHS: Dict[str, Dict[str, str]] = {
    "monthly_contribution": {
        "url": URL_EMPF_PORTAL,
        "zh_hant": "管理供款 › 提交供款資料／查閱供款期 › 未結算供款",
        "zh_hans": "管理供款 › 提交供款资料／查阅供款期 › 未结算供款",
        "en": "Manage Contributions > View Contribution Period / Submit Contribution Data > Unsettled Contributions",
    },
    "new_hire_enrolment": {
        "url": URL_EMPF_PORTAL,
        "zh_hant": "管理僱員 › 加入新僱員",
        "zh_hans": "管理雇员 › 加入新雇员",
        "en": "Manage Employee > Enrol New Employees",
    },
    "employee_termination": {
        "url": URL_EMPF_PORTAL,
        "zh_hant": "管理僱員 › 終止僱員受僱",
        "zh_hans": "管理雇员 › 终止雇员受雇",
        "en": "Manage Employee > Terminate Employees",
    },
}

_WEEKDAY_ZH = ("一", "二", "三", "四", "五", "六", "日")
_WEEKDAY_EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _validate_pos_int(value: Any, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1")
    return value


def _weekday_labels(iso_date: str) -> Tuple[str, str]:
    dt = date.fromisoformat(iso_date)
    return _WEEKDAY_ZH[dt.weekday()], _WEEKDAY_EN[dt.weekday()]


def _make_entry(
    *,
    field_key: str,
    label_zh_hant: str,
    label_zh_hans: str,
    label_en: str,
    value: str,
    copy_value: str,
    leave_blank: bool,
    severity: str,
    guidance_zh_hant: str,
    guidance_zh_hans: str,
    guidance_en: str,
) -> Dict[str, Any]:
    return {
        "field_key": field_key,
        "label_zh_hant": label_zh_hant,
        "label_zh_hans": label_zh_hans,
        "label_en": label_en,
        "value": value,
        "copy_value": copy_value,
        "leave_blank": leave_blank,
        "severity": severity,
        "guidance_zh_hant": guidance_zh_hant,
        "guidance_zh_hans": guidance_zh_hans,
        "guidance_en": guidance_en,
    }


def _build_monthly_contribution_guide(
    *,
    relevant_income_hkd: Optional[object],
    regime: str,
    is_new_hire: bool,
    start_date: Optional[str],
    period: Optional[str],
    wage_period_days: Optional[int],
    working_days: int,
    income_breakdown: Optional[Dict[str, Any]] = None,
    er_voluntary_hkd: Optional[object] = None,
    er_voluntary_rate_pct: Optional[object] = None,
    ee_voluntary_hkd: Optional[object] = None,
    ee_voluntary_rate_pct: Optional[object] = None,
    payment_date: Optional[str] = None,
) -> Dict[str, Any]:
    breakdown_result: Optional[Dict[str, Any]] = None
    if income_breakdown:
        breakdown_result = compute_relevant_income_breakdown(income_breakdown)
        if relevant_income_hkd is None or str(relevant_income_hkd).strip() == "":
            relevant_income_hkd = breakdown_result["relevant_income_hkd"]

    income = parse_hkd(relevant_income_hkd)
    if income is None or income < 0:
        raise ValueError("relevant_income_hkd must be a non-negative HKD decimal for scenario='monthly_contribution'")

    start_dt = None
    if start_date is not None and str(start_date).strip() != "":
        start_dt = parse_iso_date(str(start_date))
        if start_dt is None:
            raise ValueError("start_date must be a valid YYYY-MM-DD calendar date")

    norm_period: Optional[str] = None
    due_info: Optional[Dict[str, Any]] = None
    due_date: Optional[str] = None
    due_date_note: Optional[str] = None
    due_date_note_zh_hant: Optional[str] = None
    due_date_note_zh_hans: Optional[str] = None
    due_weekday_zh: Optional[str] = None
    due_weekday_en: Optional[str] = None
    if period is not None and str(period).strip() != "":
        norm_period = str(period).strip()
        parse_period(norm_period)
        due_info = resolve_contribution_due_date(norm_period, start_date=start_dt, regime=regime)
        due_date = due_info["effective_due_date"]
        due_date_note = due_info["note_en"]
        due_date_note_zh_hant = due_info["note_zh_hant"]
        due_date_note_zh_hans = due_info["note_zh_hans"]
        due_weekday_zh, due_weekday_en = _weekday_labels(due_date)

    pay_dt: Optional[date] = None
    if payment_date is not None and str(payment_date).strip() != "":
        pay_dt = parse_iso_date(str(payment_date))
        if pay_dt is None:
            raise ValueError("payment_date must be a valid YYYY-MM-DD calendar date")
        if due_info is None:
            raise ValueError("period is required when payment_date is supplied")

    wp_days = _validate_pos_int(wage_period_days, "wage_period_days") if wage_period_days is not None else None
    wk_days = _validate_pos_int(working_days, "working_days")

    res = calculate_mpf_by_regime(
        income,
        regime=regime,
        is_new_hire=is_new_hire,
        start_date=start_dt,
        period=norm_period,
        wage_period_days=wp_days,
        working_days=wk_days,
    )

    vol = calculate_voluntary_contributions(
        res.relevant_income,
        er_voluntary_hkd=er_voluntary_hkd,
        er_voluntary_rate_pct=er_voluntary_rate_pct,
        ee_voluntary_hkd=ee_voluntary_hkd,
        ee_voluntary_rate_pct=ee_voluntary_rate_pct,
        er_mandatory_hkd=res.employer_mandatory,
    )
    er_vol_dec = Decimal(vol["employer_voluntary_hkd"])
    ee_vol_dec = Decimal(vol["employee_voluntary_hkd"])
    total_vol_dec = Decimal(vol["total_voluntary_hkd"])
    grand_total_dec = res.total_mandatory + total_vol_dec

    late_payment: Optional[Dict[str, Any]] = None
    if pay_dt is not None and due_info is not None:
        late_payment = evaluate_late_payment_surcharge(
            mandatory_total=res.total_mandatory,
            effective_due_date=date.fromisoformat(due_info["effective_due_date"]),
            payment_date=pay_dt,
            voluntary_total=total_vol_dec,
        )

    income_str = f"{res.relevant_income:.2f}"
    er_str = f"{res.employer_mandatory:.2f}"
    ee_str = f"{res.employee_mandatory:.2f}"
    total_str = f"{res.total_mandatory:.2f}"

    entries: List[Dict[str, Any]] = [
        _make_entry(
            field_key="relevant_income",
            label_zh_hant="有關入息",
            label_zh_hans="有关入息",
            label_en="Relevant Income (RI)",
            value=income_str,
            copy_value=income_str,
            leave_blank=False,
            severity="normal",
            guidance_zh_hant="填入該供款期總有關入息（不含代通知金、遣散費或長期服務金）。",
            guidance_zh_hans="填入该供款期总有关入息（不含代通知金、遣散费或长期服务金）。",
            guidance_en="Enter total Relevant Income for the contribution period (exclude PILN, SP, and LSP).",
        )
    ]

    if res.regime in ("self_employed_monthly", "self_employed_yearly"):
        cycle_zh_hant = "每年" if res.regime == "self_employed_yearly" else "每月"
        cycle_zh_hans = "每年" if res.regime == "self_employed_yearly" else "每月"
        cycle_en = "yearly" if res.regime == "self_employed_yearly" else "monthly"
        entries.append(
            _make_entry(
                field_key="sep_mandatory",
                label_zh_hant="自僱人士強制性供款",
                label_zh_hans="自雇人士强制性供款",
                label_en="SEP Mandatory Contribution",
                value=ee_str,
                copy_value=ee_str,
                leave_blank=False,
                severity="info" if res.employee_mandatory == 0 else "normal",
                guidance_zh_hant=(
                    f"自僱人士（{cycle_zh_hant}供款週期）只需個人繳交 5% 強制性供款，無僱主 ERMC 部分。"
                ),
                guidance_zh_hans=(
                    f"自雇人士（{cycle_zh_hans}供款周期）只需个人缴纳 5% 强制性供款，无雇主 ERMC 部分。"
                ),
                guidance_en=(
                    f"Self-employed persons ({cycle_en} cycle) pay one personal 5% contribution only (no employer ERMC)."
                ),
            )
        )
    else:
        entries.append(
            _make_entry(
                field_key="ermc",
                label_zh_hant="ERMC 僱主強制性供款",
                label_zh_hans="ERMC 雇主强制性供款",
                label_en="Employer Mandatory Contribution (ERMC)",
                value=er_str,
                copy_value=er_str,
                leave_blank=False,
                severity="normal",
                guidance_zh_hant="一般僱員自入職首日起計算，無 30 日免供期。",
                guidance_zh_hans="一般雇员自入职首日起计算，无 30 日免供期。",
                guidance_en="Employer mandatory contribution applies from Day 1 (no 30-day contribution holiday).",
            )
        )

        if res.band == "new_hire_contribution_holiday":
            entries.append(
                _make_entry(
                    field_key="eemc",
                    label_zh_hant="EEMC 僱員強制性供款",
                    label_zh_hans="EEMC 雇员强制性供款",
                    label_en="Employee Mandatory Contribution (EEMC)",
                    value="",
                    copy_value="",
                    leave_blank=True,
                    severity="warning",
                    guidance_zh_hant="首 30 日免供期內，請將 EEMC 欄位留空（切勿填寫 0）。",
                    guidance_zh_hans="首 30 日免供期内，请将 EEMC 栏位留空（切勿填写 0）。",
                    guidance_en="Leave EEMC blank during the 30-day contribution holiday (do NOT enter 0).",
                )
            )
        elif res.band in ("below_min_threshold", "non_monthly_below_min"):
            entries.append(
                _make_entry(
                    field_key="eemc",
                    label_zh_hant="EEMC 僱員強制性供款",
                    label_zh_hans="EEMC 雇员强制性供款",
                    label_en="Employee Mandatory Contribution (EEMC)",
                    value="0.00",
                    copy_value="0.00",
                    leave_blank=False,
                    severity="info",
                    guidance_zh_hant="有關入息低於法定最低門檻，僱員獲豁免供款；提交前請核對積金易畫面要求填寫 0.00 或留空。",
                    guidance_zh_hans="有关入息低于法定最低门槛，雇员获豁免供款；提交前请核对积金易画面要求填写 0.00 或留空。",
                    guidance_en="Relevant income is below the statutory minimum threshold (EE exempt); confirm whether your active eMPF screen expects 0.00 or blank.",
                )
            )
        else:
            entries.append(
                _make_entry(
                    field_key="eemc",
                    label_zh_hant="EEMC 僱員強制性供款",
                    label_zh_hans="EEMC 雇员强制性供款",
                    label_en="Employee Mandatory Contribution (EEMC)",
                    value=ee_str,
                    copy_value=ee_str,
                    leave_blank=False,
                    severity="normal",
                    guidance_zh_hant="填入僱員強制性供款金額（與僱員糧單扣除金額一致）。",
                    guidance_zh_hans="填入雇员强制性供款金额（与雇员粮单扣除金额一致）。",
                    guidance_en="Enter the employee mandatory contribution matching payroll deduction.",
                )
            )

    if er_vol_dec > 0:
        tax_note_zh_hant = "僱主總供款已超過僱員年入息 15% 利得稅扣稅上限，超出部分不可扣稅。" if vol["exceeds_15pct_tax_deduction_cap"] else "僱主強制及自願性供款合共可扣減利得稅（上限為僱員年入息 15%），且轉制後 ERVC 仍可對沖遣散費／長服金。"
        tax_note_zh_hans = "雇主总供款已超过雇员年入息 15% 利得税扣税上限，超出部分不可扣税。" if vol["exceeds_15pct_tax_deduction_cap"] else "雇主强制及自愿性供款合共可扣减利得税（上限为雇员年入息 15%），且转制后 ERVC 仍可对冲遣散费／长服金。"
        tax_note_en = "Total employer contributions exceed the 15% profits-tax deduction cap." if vol["exceeds_15pct_tax_deduction_cap"] else "Employer ERMC + ERVC are profits-tax deductible up to 15% of total emoluments, and ERVC remains offsetting-eligible."
        entries.append(
            _make_entry(
                field_key="ervc",
                label_zh_hant="ERVC 僱主自願性供款",
                label_zh_hans="ERVC 雇主自愿性供款",
                label_en="Employer Voluntary (ERVC)",
                value=vol["employer_voluntary_hkd"],
                copy_value=vol["employer_voluntary_hkd"],
                leave_blank=False,
                severity="warning" if vol["exceeds_15pct_tax_deduction_cap"] else "info",
                guidance_zh_hant=tax_note_zh_hant,
                guidance_zh_hans=tax_note_zh_hans,
                guidance_en=tax_note_en,
            )
        )

    if ee_vol_dec > 0:
        entries.append(
            _make_entry(
                field_key="eevc",
                label_zh_hant="EEVC 僱員自願性供款",
                label_zh_hans="EEVC 雇员自愿性供款",
                label_en="Employee Voluntary (EEVC)",
                value=vol["employee_voluntary_hkd"],
                copy_value=vol["employee_voluntary_hkd"],
                leave_blank=False,
                severity="info",
                guidance_zh_hant="自願性供款不受每月 $30,000 上限限制，且不計入法定 5% 遲交附加費基數。",
                guidance_zh_hans="自愿性供款不受每月 $30,000 上限限制，且不计入法定 5% 迟交附加费基数。",
                guidance_en="Voluntary contributions are uncapped above HK$30,000 and excluded from the statutory 5% surcharge base.",
            )
        )

    if late_payment is not None and late_payment["is_late"]:
        entries.append(
            _make_entry(
                field_key="surcharge_5pct",
                label_zh_hant="5% 法定遲交附加費",
                label_zh_hans="5% 法定迟交附加费",
                label_en="5% Late Surcharge",
                value=late_payment["surcharge_hkd"],
                copy_value=late_payment["surcharge_hkd"],
                leave_blank=False,
                severity="error",
                guidance_zh_hant=late_payment["note_zh_hant"],
                guidance_zh_hans=late_payment["note_zh_hans"],
                guidance_en=late_payment["note_en"],
            )
        )

    stale_warn = get_staleness_warning()
    notes_list = list(res.notes)
    if stale_warn:
        notes_list.append(stale_warn)

    calc_payload: Dict[str, Any] = {
        "regime": res.regime,
        "relevant_income_hkd": income_str,
        "band": res.band,
        "employer_mandatory_hkd": er_str,
        "employee_mandatory_hkd": ee_str,
        "total_mandatory_hkd": total_str,
        "employer_voluntary_hkd": vol["employer_voluntary_hkd"],
        "employee_voluntary_hkd": vol["employee_voluntary_hkd"],
        "total_voluntary_hkd": vol["total_voluntary_hkd"],
        "grand_total_hkd": f"{grand_total_dec:.2f}",
        "exceeds_15pct_tax_deduction_cap": vol["exceeds_15pct_tax_deduction_cap"],
        "employer_tax_cap_15pct_hkd": vol["employer_tax_cap_15pct_hkd"],
        "contribution_due_date": due_date,
        "standard_period_due_date": due_info["standard_effective_due_date"] if due_info else None,
        "is_first_contribution_grace": bool(due_info["is_first_contribution_grace"]) if due_info else False,
        "day_60_date": due_info["day_60_date"] if due_info else None,
        "due_date_shifted": bool(due_info["shifted"]) if due_info else False,
        "contribution_due_date_note": due_date_note,
        "contribution_due_date_note_zh_hant": due_date_note_zh_hant,
        "contribution_due_date_note_zh_hans": due_date_note_zh_hans,
        "due_date_weekday_zh_hant": due_weekday_zh,
        "due_date_weekday_en": due_weekday_en,
        "late_payment": late_payment,
        "income_breakdown": breakdown_result,
        "notes": notes_list,
    }
    if res.holiday is not None:
        calc_payload["holiday_evaluation"] = {
            "start_date": res.holiday.start_date.isoformat(),
            "day_30_date": res.holiday.day_30_date.isoformat(),
            "first_calendar_ee_period": res.holiday.first_calendar_ee_period,
            "period": res.holiday.period,
            "ee_exempt_for_calendar_period": res.holiday.ee_exempt_for_calendar_period,
        }

    path_info = _PORTAL_PATHS["monthly_contribution"]
    steps_zh_hant = [
        f"親自登入 {URL_EMPF_PORTAL}（智方便或已登記帳戶，本工具絕不代登入）。",
        f"依序前往：{path_info['zh_hant']}，開啟對應供款期。",
        "逐項核對並複製上方數值填入對應欄位；若標示免供期留空，請勿輸入 0。",
        "提交後於「作出供款」查閱帳單編號（#RSD...），並由獲授權人員確認付款。",
    ]
    steps_en = [
        f"Sign in directly at {URL_EMPF_PORTAL} (this toolkit never handles credentials, iAM Smart, or OTP).",
        f"Navigate to: {path_info['en']} and open the relevant contribution period.",
        "Copy each verified figure above into the portal; leave EEMC blank (not 0) when flagged for the 30-day holiday.",
        "After submission, review the generated bill in Make Contributions and authorise payment manually.",
    ]

    sources = list(res.official_sources)
    if URL_EMPF_PORTAL not in sources:
        sources.append(URL_EMPF_PORTAL)

    return {
        "ok": True,
        "scenario": "monthly_contribution",
        "supported": True,
        "portal_path": dict(path_info),
        "field_entries": entries,
        "calculation": calc_payload,
        "steps_zh_hant": steps_zh_hant,
        "steps_en": steps_en,
        "human_review_required": True,
        "official_sources": sources,
        "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
        "staleness_warning": stale_warn,
    }


def _build_new_hire_guide(
    *,
    start_date: Optional[str],
    age: Optional[int],
    as_of_date: Optional[str],
    period: Optional[str],
    employee_category: str,
    scheme_type: str,
    is_domestic_helper: bool,
    expected_duration_days: Optional[int],
    overseas_visa_months: Optional[int] = None,
    has_overseas_retirement_scheme: bool = False,
) -> Dict[str, Any]:
    if not start_date or not str(start_date).strip():
        raise ValueError("start_date is required (YYYY-MM-DD) for scenario='new_hire_enrolment'")
    start_dt = parse_iso_date(str(start_date))
    if start_dt is None:
        raise ValueError("start_date must be a valid YYYY-MM-DD calendar date")

    as_of_dt = None
    if as_of_date is not None and str(as_of_date).strip() != "":
        as_of_dt = parse_iso_date(str(as_of_date))
        if as_of_dt is None:
            raise ValueError("as_of_date must be a valid YYYY-MM-DD calendar date")

    norm_period: Optional[str] = None
    if period is not None and str(period).strip() != "":
        norm_period = str(period).strip()
        parse_period(norm_period)

    if age is not None and (not isinstance(age, int) or isinstance(age, bool) or age < 0):
        raise ValueError("age must be a non-negative integer")

    duration = (
        _validate_pos_int(expected_duration_days, "expected_duration_days")
        if expected_duration_days is not None
        else None
    )

    ev = evaluate_new_hire_enrolment(
        start_dt,
        age=age,
        as_of_date=as_of_dt,
        period=norm_period,
        employee_category=employee_category,
        scheme_type=scheme_type,
        is_domestic_helper=is_domestic_helper,
        expected_duration_days=duration,
        overseas_visa_months=overseas_visa_months,
        has_overseas_retirement_scheme=has_overseas_retirement_scheme,
    )

    deadline_iso = ev.enrolment_deadline.isoformat() if ev.enrolment_deadline else None
    dl_weekday_zh, dl_weekday_en = _weekday_labels(deadline_iso) if deadline_iso else (None, None)

    entries: List[Dict[str, Any]] = []
    if not ev.supported:
        entries.append(
            _make_entry(
                field_key="scheme_notice",
                label_zh_hant="計劃支援狀態",
                label_zh_hans="计划支援状态",
                label_en="Scheme Support Status",
                value="ORSO — 不支援",
                copy_value="",
                leave_blank=True,
                severity="error",
                guidance_zh_hant="職業退休計劃（ORSO）屬獨立條例體系，不在積金易平台範圍內，請直接聯絡計劃管理人。",
                guidance_zh_hans="职业退休计划（ORSO）属独立条例体系，不在积金易平台范围内，请直接联络计划管理人。",
                guidance_en="ORSO schemes sit outside eMPF. Consult your ORSO administrator directly.",
            )
        )
    elif ev.enrolment_required is False:
        entries.append(
            _make_entry(
                field_key="enrolment_status",
                label_zh_hant="登記判斷",
                label_zh_hans="登记判断",
                label_en="Enrolment Determination",
                value="獲法定豁免（無須登記）",
                copy_value="",
                leave_blank=True,
                severity="info",
                guidance_zh_hant=" ".join(ev.reasons),
                guidance_zh_hans=" ".join(ev.reasons),
                guidance_en=" ".join(ev.reasons),
            )
        )
    else:
        dl_severity = "normal"
        if ev.deadline_status == "overdue":
            dl_severity = "error"
        elif ev.deadline_status in ("due_soon", "day_1_required"):
            dl_severity = "warning"

        entries.append(
            _make_entry(
                field_key="start_date",
                label_zh_hant="受僱開始日期",
                label_zh_hans="受雇开始日期",
                label_en="Employment Start Date",
                value=ev.start_date.isoformat(),
                copy_value=ev.start_date.isoformat(),
                leave_blank=False,
                severity="normal",
                guidance_zh_hant="核對僱傭合約上的正式入職日期（YYYY-MM-DD）。",
                guidance_zh_hans="核对雇佣合约上的正式入职日期（YYYY-MM-DD）。",
                guidance_en="Confirm exact start date from the employment contract (YYYY-MM-DD).",
            )
        )
        if deadline_iso:
            dl_hint = (
                f"最遲須於 {deadline_iso}（{dl_weekday_zh}）前完成登記"
                + (
                    "（已逾期，請立即處理並向積金易查詢補供安排）。"
                    if ev.deadline_status == "overdue"
                    else ("（入職首日起適用，無 60 日寬限期）。" if ev.deadline_status == "day_1_required" else "。")
                )
            )
            dl_hint_en = (
                f"Submit enrolment on or before {deadline_iso} ({dl_weekday_en})"
                + (
                    " (OVERDUE — action required immediately)."
                    if ev.deadline_status == "overdue"
                    else (" (Day-1 coverage required; no 60-day threshold)." if ev.deadline_status == "day_1_required" else ".")
                )
            )
            entries.append(
                _make_entry(
                    field_key="enrolment_deadline",
                    label_zh_hant="法定登記截止日",
                    label_zh_hans="法定登记截止日",
                    label_en="Statutory Enrolment Deadline",
                    value=deadline_iso,
                    copy_value=deadline_iso,
                    leave_blank=False,
                    severity=dl_severity,
                    guidance_zh_hant=dl_hint,
                    guidance_zh_hans=dl_hint,
                    guidance_en=dl_hint_en,
                )
            )
        entries.append(
            _make_entry(
                field_key="recommended_regime",
                label_zh_hant="建議供款制度",
                label_zh_hans="建议供款制度",
                label_en="Recommended Regime",
                value=ev.recommended_regime,
                copy_value=ev.recommended_regime,
                leave_blank=False,
                severity="info",
                guidance_zh_hant="於積金易核對所屬強積金計劃類別（集成信託或行業計劃）。",
                guidance_zh_hans="于积金易核对所属强积金计划类别（集成信托或行业计划）。",
                guidance_en="Confirm scheme type (Master Trust vs Industry Scheme) inside eMPF.",
            )
        )
        if ev.holiday is not None:
            entries.append(
                _make_entry(
                    field_key="first_calendar_ee_period",
                    label_zh_hant="僱員首次須供款月份（曆月參考）",
                    label_zh_hans="雇员首次须供款月份（历月参考）",
                    label_en="First Calendar EE Contribution Period",
                    value=ev.holiday.first_calendar_ee_period,
                    copy_value=ev.holiday.first_calendar_ee_period,
                    leave_blank=False,
                    severity="warning",
                    guidance_zh_hant=f"第 30 日為 {ev.holiday.day_30_date.isoformat()}；此前供款期之僱員 EEMC 免供（請留空）。",
                    guidance_zh_hans=f"第 30 日为 {ev.holiday.day_30_date.isoformat()}；此前供款期之雇员 EEMC 免供（请留空）。",
                    guidance_en=f"Day 30 is {ev.holiday.day_30_date.isoformat()}; leave EEMC blank for prior calendar periods.",
                )
            )

    reasons_zh_hant: List[str] = []
    reasons_zh_hans: List[str] = []
    checklist_zh_hant: List[str] = []
    checklist_zh_hans: List[str] = []
    if not ev.supported:
        reasons_zh_hant.append("職業退休計劃（ORSO）屬獨立條例體系，不在積金易平台範圍內，本工具不支援。")
        reasons_zh_hans.append("职业退休计划（ORSO）属独立条例体系，不在积金易平台范围内，本工具不支持。")
        checklist_zh_hant.append("請直接聯絡閣下之 ORSO 計劃管理人查詢登記及供款安排。")
        checklist_zh_hans.append("请直接联络阁下之 ORSO 计划管理人查询登记及供款安排。")
    elif ev.recommended_regime == "exempt_overseas_retirement_scheme":
        reasons_zh_hant.append("持工作簽證來港且已參加海外退休保障計劃之外籍僱員，依法獲豁免參加香港強積金。")
        reasons_zh_hans.append("持工作签证来港且已参加海外退休保障计划之外籍雇员，依法获豁免参加香港强积金。")
        checklist_zh_hant.append("請妥善保存海外退休計劃成員證明及入境事務處批出之逗留許可紀錄。")
        checklist_zh_hans.append("请妥善保存海外退休计划成员证明及入境事务处批出之逗留许可纪录。")
        checklist_zh_hant.append("如該海外退休計劃保障於在港工作期間終止，須於 60 日內補辦強積金登記。")
        checklist_zh_hans.append("如该海外退休计划保障于在港工作期间终止，须于 60 日内补办强积金登记。")
    elif ev.recommended_regime == "exempt_overseas_13_months":
        reasons_zh_hant.append(f"獲入境事務處批准在港逗留不超過 13 個月（{overseas_visa_months} 個月）之外籍僱員，獲法定豁免參加強積金。")
        reasons_zh_hans.append(f"获入境事务处批准在港逗留不超过 13 个月（{overseas_visa_months} 个月）之外籍雇员，获法定豁免参加强积金。")
        checklist_zh_hant.append("13 個月期限以簽證批出之逗留期限計算，並非以僱傭合約年期計算。")
        checklist_zh_hans.append("13 个月期限以签证批出之逗留期限计算，并非以雇佣合约年期计算。")
        checklist_zh_hant.append("如日後續簽導致累計獲准逗留超過 13 個月（且無海外退休計劃），須於超期首日起計 60 日內登記。")
        checklist_zh_hans.append("如日后续签导致累计获准逗留超过 13 个月（且无海外退休计划），须于超期首日起计 60 日内登记。")
    elif ev.recommended_regime == "exempt_domestic_helper":
        reasons_zh_hant.append("於私人住戶從事家務工作之家庭傭工獲法定豁免參加強積金。")
        reasons_zh_hans.append("于私人住户从事家务工作之家庭佣工获法定豁免参加强积金。")
        checklist_zh_hant.append("請確認有關受僱性質確屬私人住戶之家庭傭工。")
        checklist_zh_hans.append("请确认有关受雇性质确属私人住户之家庭佣工。")
    elif ev.recommended_regime == "exempt_age":
        reasons_zh_hant.append("該年齡不在香港強積金 18 至 64 歲強制性涵蓋範圍內。")
        reasons_zh_hans.append("该年龄不在香港强积金 18 至 64 岁强制性涵盖范围内。")
        checklist_zh_hant.append("如員工未滿 18 歲，請留意其年滿 18 歲生日時須重新檢視登記義務。")
        checklist_zh_hans.append("如员工未满 18 岁，请留意其年满 18 岁生日时须重新检视登记义务。")
    elif ev.recommended_regime == "exempt_under_60_days":
        reasons_zh_hant.append("非臨時性之一般僱員若預期連續受僱少於 60 日，一般無須強制登記。")
        reasons_zh_hans.append("非临时性之一般雇员若预期连续受雇少于 60 日，一般无须强制登记。")
        checklist_zh_hant.append("如合約後來延長至連續受僱滿 60 日或以上，須由入職首日起追溯登記及供款。")
        checklist_zh_hans.append("如合约后来延长至连续受雇满 60 日或以上，须由入职首日起追溯登记及供款。")
    elif ev.employee_category == "casual":
        reasons_zh_hant.append("飲食及建造業臨時僱員無 60 日寬限期，亦無首 30 日免供期，須由首日起供款。")
        reasons_zh_hans.append("饮食及建造业临时雇员无 60 日宽限期，亦无首 30 日免供期，须由首日起供款。")
        checklist_zh_hant.append("向臨時僱員索取行業計劃成員卡／帳戶資料，並依官方日薪供款級別表（$10–$50）計算。")
        checklist_zh_hans.append("向临时雇员索取行业计划成员卡／账户资料，并依官方日薪供款级别表（$10–$50）计算。")
        checklist_zh_hant.append("一般於發薪日下一個工作日內（或按行業計劃所選週期）繳交供款。")
        checklist_zh_hans.append("一般于发薪日下一个工作日内（或按行业计划所选周期）缴交供款。")
    elif ev.employee_category == "self_employed":
        reasons_zh_hant.append(f"年滿 18 至 64 歲之自僱人士（獨資東主／合夥人）須於成為自僱人士後 60 日內登記（截止日：{deadline_iso}）。")
        reasons_zh_hans.append(f"年满 18 至 64 岁之自雇人士（独资东主／合伙人）须于成为自雇人士后 60 日内登记（截止日：{deadline_iso}）。")
        checklist_zh_hant.append("選擇按月或按年供款週期；即使預計入息低於下限亦須登記。")
        checklist_zh_hans.append("选择按月或按年供款周期；即使预计入息低于下限亦须登记。")
    else:
        reasons_zh_hant.append(
            f"一般僱員（全職或兼職受僱滿 60 日）最遲須於 {deadline_iso}（{dl_weekday_zh}）或之前完成登記；僱主須由入職首日起供款。"
        )
        reasons_zh_hans.append(
            f"一般雇员（全职或兼职受雇满 60 日）最迟须于 {deadline_iso}（{dl_weekday_zh}）或之前完成登记；雇主须由入职首日起供款。"
        )
        checklist_zh_hant.append(f"於 {deadline_iso} 或之前親自登入積金易「管理僱員 › 加入新僱員」完成登記。")
        checklist_zh_hans.append(f"于 {deadline_iso} 或之前亲自登录积金易「管理雇员 › 加入新雇员」完成登记。")
        if ev.holiday is not None:
            checklist_zh_hant.append(
                f"按曆月計算，僱員供款（EEMC）將由 {ev.holiday.first_calendar_ee_period} 起開始扣除；此前免供期請將 EEMC 留空，切勿填寫 0。"
            )
            checklist_zh_hans.append(
                f"按历月计算，雇员供款（EEMC）将由 {ev.holiday.first_calendar_ee_period} 起开始扣除；此前免供期请将 EEMC 留空，切勿填写 0。"
            )

    first_contrib_due: Optional[str] = None
    if ev.supported and ev.enrolment_required and ev.employee_category == "regular" and ev.enrolment_deadline is not None:
        d60_period = f"{ev.enrolment_deadline.year:04d}-{ev.enrolment_deadline.month:02d}"
        first_contrib_due = resolve_contribution_due_date(d60_period, start_date=ev.start_date, regime="regular_monthly")["effective_due_date"]

    eval_payload: Dict[str, Any] = {
        "supported": ev.supported,
        "enrolment_required": ev.enrolment_required,
        "recommended_regime": ev.recommended_regime,
        "scheme_type": ev.scheme_type,
        "employee_category": ev.employee_category,
        "start_date": ev.start_date.isoformat(),
        "enrolment_deadline": deadline_iso,
        "first_contribution_due_date": first_contrib_due,
        "deadline_weekday_zh_hant": dl_weekday_zh,
        "deadline_weekday_en": dl_weekday_en,
        "days_until_deadline": ev.days_until_deadline,
        "deadline_status": ev.deadline_status,
        "reasons": list(ev.reasons),
        "reasons_zh_hant": reasons_zh_hant,
        "reasons_zh_hans": reasons_zh_hans,
        "checklist": list(ev.checklist),
        "checklist_zh_hant": checklist_zh_hant,
        "checklist_zh_hans": checklist_zh_hans,
    }
    if ev.holiday is not None:
        eval_payload["holiday_evaluation"] = {
            "start_date": ev.holiday.start_date.isoformat(),
            "day_30_date": ev.holiday.day_30_date.isoformat(),
            "first_calendar_ee_period": ev.holiday.first_calendar_ee_period,
            "period": ev.holiday.period,
            "ee_exempt_for_calendar_period": ev.holiday.ee_exempt_for_calendar_period,
        }

    path_info = _PORTAL_PATHS["new_hire_enrolment"]
    steps_zh_hant = [
        f"親自登入 {URL_EMPF_PORTAL}（智方便或已登記帳戶）。",
        f"依序前往：{path_info['zh_hant']}。",
        "準備僱員個人資料、受僱開始日期與僱員類別（此等敏感資料切勿輸入 AI 或本網站）。",
        "確認法定登記截止日前完成提交，並提醒僱員自行選擇基金組合。",
    ]
    steps_en = [
        f"Sign in directly at {URL_EMPF_PORTAL}.",
        f"Navigate to: {path_info['en']}.",
        "Prepare employee identity details and start date locally (never paste PII into AI or this site).",
        "Submit enrolment before the statutory deadline and remind the employee to complete fund selection.",
    ]

    sources = list(ev.official_sources)
    if URL_EMPF_PORTAL not in sources:
        sources.append(URL_EMPF_PORTAL)

    return {
        "ok": True,
        "scenario": "new_hire_enrolment",
        "supported": ev.supported,
        "portal_path": dict(path_info),
        "field_entries": entries,
        "evaluation": eval_payload,
        "steps_zh_hant": steps_zh_hant,
        "steps_en": steps_en,
        "human_review_required": True,
        "official_sources": sources,
        "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
        "staleness_warning": get_staleness_warning(),
    }


def _build_termination_guide(
    *,
    start_date: Optional[str],
    termination_date: Optional[str],
    scheme_type: str,
    employee_category: str,
) -> Dict[str, Any]:
    if not start_date or not str(start_date).strip() or not termination_date or not str(termination_date).strip():
        raise ValueError("start_date and termination_date are required (YYYY-MM-DD) for scenario='employee_termination'")
    start_dt = parse_iso_date(str(start_date))
    term_dt = parse_iso_date(str(termination_date))
    if start_dt is None or term_dt is None:
        raise ValueError("start_date and termination_date must be valid YYYY-MM-DD calendar dates")

    ev = evaluate_employee_termination(
        start_dt,
        term_dt,
        scheme_type=scheme_type,
        employee_category=employee_category,
    )

    rep_weekday_zh, rep_weekday_en = _weekday_labels(ev.reporting_deadline) if ev.reporting_deadline else (None, None)

    entries: List[Dict[str, Any]] = []
    if not ev.supported:
        entries.append(
            _make_entry(
                field_key="scheme_notice",
                label_zh_hant="計劃支援狀態",
                label_zh_hans="计划支援状态",
                label_en="Scheme Support Status",
                value="ORSO — 不支援",
                copy_value="",
                leave_blank=True,
                severity="error",
                guidance_zh_hant=ev.offsetting_summary,
                guidance_zh_hans=ev.offsetting_summary,
                guidance_en=ev.offsetting_summary,
            )
        )
    else:
        entries.append(
            _make_entry(
                field_key="last_date_of_employment",
                label_zh_hant="最後受僱日期",
                label_zh_hans="最后受雇日期",
                label_en="Last Date of Employment",
                value=ev.termination_date.isoformat(),
                copy_value=ev.termination_date.isoformat(),
                leave_blank=False,
                severity="normal",
                guidance_zh_hant="填入實際最後受僱日期（YYYY-MM-DD），尾糧須同步排除代通知金、遣散費及長期服務金。",
                guidance_zh_hans="填入实际最后受雇日期（YYYY-MM-DD），尾粮须同步排除代通知金、遣散费及长期服务金。",
                guidance_en="Enter exact last date of employment (YYYY-MM-DD). Exclude PILN, SP, and LSP from final Relevant Income.",
            )
        )
        if ev.reporting_required_to_empf and ev.reporting_deadline:
            entries.append(
                _make_entry(
                    field_key="reporting_deadline",
                    label_zh_hant="離職通知截止日",
                    label_zh_hans="离职通知截止日",
                    label_en="Termination Reporting Deadline",
                    value=ev.reporting_deadline,
                    copy_value=ev.reporting_deadline,
                    leave_blank=False,
                    severity="warning",
                    guidance_zh_hant=f"須於 {ev.reporting_deadline}（{rep_weekday_zh}）或之前於積金易完成離職申報及最後供款。",
                    guidance_zh_hans=f"须于 {ev.reporting_deadline}（{rep_weekday_zh}）或之前于积金易完成离职申报及最后供款。",
                    guidance_en=f"Notify eMPF and remit final contributions on or before {ev.reporting_deadline} ({rep_weekday_en}).",
                )
            )
        else:
            entries.append(
                _make_entry(
                    field_key="reporting_not_required",
                    label_zh_hant="離職申報要求",
                    label_zh_hans="离职申报要求",
                    label_en="Termination Notice Requirement",
                    value="無須向積金易提交離職通知",
                    copy_value="",
                    leave_blank=True,
                    severity="info",
                    guidance_zh_hant="行業計劃臨時僱員無須提交離職通知；只需確保已清付截至最後工作日之供款。",
                    guidance_zh_hans="行业计划临时雇员无须提交离职通知；只需确保已清付截至最后工作日之供款。",
                    guidance_en="Industry Scheme casual employees do not require termination notice; ensure final daily contributions are remitted.",
                )
            )
        entries.append(
            _make_entry(
                field_key="offsetting_transition_status",
                label_zh_hant="2025-05-01 取消對沖轉制分類",
                label_zh_hans="2025-05-01 取消对冲转制分类",
                label_en="1 May 2025 Offsetting Transition Status",
                value=ev.offsetting_transition_status,
                copy_value=ev.offsetting_transition_status,
                leave_blank=False,
                severity="warning" if ev.offsetting_transition_status != "pre_transition_only" else "info",
                guidance_zh_hant=ev.offsetting_summary,
                guidance_zh_hans=ev.offsetting_summary,
                guidance_en=ev.offsetting_summary,
            )
        )

    employment_days = (ev.termination_date - ev.start_date).days + 1
    if not ev.supported:
        off_zh_hant = "職業退休計劃（ORSO）不在積金易平台範圍內，請直接向計劃管理人查詢取消對沖轉制規定。"
        off_zh_hans = "职业退休计划（ORSO）不在积金易平台范围内，请直接向计划管理人查询取消对冲转制规定。"
        excl_zh_hant: List[str] = []
        excl_zh_hans: List[str] = []
    elif ev.offsetting_transition_status == "under_60_days_exempt":
        off_zh_hant = f"連續受僱僅 {employment_days} 日（少於 60 日門檻）：一般僱員及僱主雙方均無須作強制性供款；如未曾預先登記，亦無須向積金易提交離職通知。"
        off_zh_hans = f"连续受雇仅 {employment_days} 日（少于 60 日门槛）：一般雇员及雇主双方均无须作强制性供款；如未曾预先登记，亦无须向积金易提交离职通知。"
        excl_zh_hant = [
            "代通知金（不計入有關入息）",
            "法定遣散費（不計入有關入息）",
            "法定長期服務金（不計入有關入息）",
        ]
        excl_zh_hans = [
            "代通知金（不计入有关入息）",
            "法定遣散费（不计入有关入息）",
            "法定长期服务金（不计入有关入息）",
        ]
    else:
        if ev.offsetting_transition_status == "pre_transition_only":
            off_zh_hant = "受僱期於 2025 年 5 月 1 日轉制日前完結，沿用取消對沖前之舊有對沖規則。"
            off_zh_hans = "受雇期于 2025 年 5 月 1 日转制日前完结，沿用取消对冲前之旧有对冲规则。"
        elif ev.offsetting_transition_status == "post_transition_only_no_ermc_offset":
            off_zh_hant = "於 2025 年 5 月 1 日或之後入職：僱主強制性供款（ERMC）不可用作對沖遣散費或長期服務金；僱主自願性供款仍可使用。"
            off_zh_hans = "于 2025 年 5 月 1 日或之后入职：雇主强制性供款（ERMC）不可用作对冲遣散费或长期服务金；雇主自愿性供款仍可使用。"
        else:
            off_zh_hant = "年資橫跨 2025 年 5 月 1 日轉制日：遣散費／長期服務金須分為「轉制前（ERMC 可對沖）」及「轉制後（ERMC 不可對沖）」兩段計算。"
            off_zh_hans = "年资横跨 2025 年 5 月 1 日转制日：遣散费／长期服务金须分为「转制前（ERMC 可对冲）」及「转制后（ERMC 不可对冲）」两段计算。"
        excl_zh_hant = [
            "代通知金（不計入有關入息）",
            "法定遣散費（不計入有關入息）",
            "法定長期服務金（不計入有關入息）",
        ]
        excl_zh_hans = [
            "代通知金（不计入有关入息）",
            "法定遣散费（不计入有关入息）",
            "法定长期服务金（不计入有关入息）",
        ]

    rep_note_zh_hant: Optional[str] = None
    rep_note_zh_hans: Optional[str] = None
    if ev.offsetting_transition_status == "under_60_days_exempt":
        rep_note_zh_hant = f"受僱共 {employment_days} 日（少於 60 日），一般情況無須向積金易申報離職。"
        rep_note_zh_hans = f"受雇共 {employment_days} 日（少于 60 日），一般情况无须向积金易申报离职。"
    elif not ev.reporting_required_to_empf and ev.supported:
        rep_note_zh_hant = "行業計劃臨時僱員無須向積金易提交離職通知，只需清付最後工作日供款。"
        rep_note_zh_hans = "行业计划临时雇员无须向积金易提交离职通知，只需清付最后工作日供款。"
    elif ev.reporting_deadline and ev.reporting_deadline_note and ("Saturday" in ev.reporting_deadline_note or "Sunday" in ev.reporting_deadline_note):
        rep_note_zh_hant = f"{ev.reporting_deadline}（{rep_weekday_zh}）適逢週末，法定截止日順延至下一個工作日。"
        rep_note_zh_hans = f"{ev.reporting_deadline}（{rep_weekday_zh}）适逢周末，法定截止日顺延至下一个工作日。"

    official_calculator: Optional[Dict[str, Any]] = None
    if ev.supported and ev.offsetting_transition_status not in ("under_60_days_exempt", "not_supported"):
        official_calculator = {
            "name_zh_hant": "勞工處「計得掂」網上計算機",
            "name_zh_hans": "劳工处「计得掂」网上计算机",
            "name_en": "Labour Department EasyCal Calculator",
            "url_tc": URL_LABOUR_EASYCAL_TC,
            "url_sc": URL_LABOUR_EASYCAL_SC,
            "url_en": URL_LABOUR_EASYCAL_EN,
            "subsidy_url": URL_OFFSETTING_SUBSIDY_TC,
            "prep_items_zh_hant": [
                "受僱開始日期及最後受僱日期（已填入：" + ev.start_date.isoformat() + " 至 " + ev.termination_date.isoformat() + "）",
                "最後一個月薪金或過往 12 個月平均月薪（上限參考 $22,500）",
                "轉制前（2025-04-30 或之前）及轉制後累積的僱主強制性／自願性供款結餘",
            ],
            "prep_items_zh_hans": [
                "受雇开始日期及最后受雇日期（已填入：" + ev.start_date.isoformat() + " 至 " + ev.termination_date.isoformat() + "）",
                "最后一个月薪金或过往 12 个月平均月薪（上限参考 $22,500）",
                "转制前（2025-04-30 或之前）及转制后累积的雇主强制性／自愿性供款结余",
            ],
            "prep_items_en": [
                f"Employment dates ({ev.start_date.isoformat()} to {ev.termination_date.isoformat()})",
                "Final monthly wages or 12-month average monthly wages (reference cap HK$22,500)",
                "Employer mandatory / voluntary accrued benefit balances pre- and post-1 May 2025",
            ],
        }

    eval_payload: Dict[str, Any] = {
        "supported": ev.supported,
        "scheme_type": ev.scheme_type,
        "employee_category": ev.employee_category,
        "start_date": ev.start_date.isoformat(),
        "termination_date": ev.termination_date.isoformat(),
        "employment_days": employment_days,
        "reporting_required_to_empf": ev.reporting_required_to_empf,
        "reporting_deadline": ev.reporting_deadline,
        "reporting_deadline_weekday_zh_hant": rep_weekday_zh,
        "reporting_deadline_weekday_en": rep_weekday_en,
        "reporting_deadline_note": ev.reporting_deadline_note,
        "reporting_deadline_note_zh_hant": rep_note_zh_hant,
        "reporting_deadline_note_zh_hans": rep_note_zh_hans,
        "offsetting_transition_status": ev.offsetting_transition_status,
        "offsetting_summary": ev.offsetting_summary,
        "offsetting_summary_zh_hant": off_zh_hant,
        "offsetting_summary_zh_hans": off_zh_hans,
        "final_pay_exclusions": list(ev.final_pay_exclusions),
        "final_pay_exclusions_zh_hant": excl_zh_hant,
        "final_pay_exclusions_zh_hans": excl_zh_hans,
        "official_calculator": official_calculator,
        "checklist": list(ev.checklist),
    }

    path_info = _PORTAL_PATHS["employee_termination"]
    steps_zh_hant = [
        f"親自登入 {URL_EMPF_PORTAL}（智方便或已登記帳戶）。",
        f"依序前往：{path_info['zh_hant']}。",
        "核對最後受僱日期與尾糧有關入息（剔除代通知金、遣散費及長期服務金）。",
        "如涉及遣散費或長期服務金，請先透過勞工處官方計算機核實轉制前後分段金額。",
    ]
    steps_en = [
        f"Sign in directly at {URL_EMPF_PORTAL}.",
        f"Navigate to: {path_info['en']}.",
        "Verify the last employment date and final Relevant Income (exclude PILN, SP, and LSP).",
        "If SP/LSP is payable, verify pre-/post-transition figures with the Labour Department calculator before filing.",
    ]

    sources = list(ev.official_sources)
    if URL_EMPF_PORTAL not in sources:
        sources.append(URL_EMPF_PORTAL)

    return {
        "ok": True,
        "scenario": "employee_termination",
        "supported": ev.supported,
        "portal_path": dict(path_info),
        "field_entries": entries,
        "evaluation": eval_payload,
        "steps_zh_hant": steps_zh_hant,
        "steps_en": steps_en,
        "human_review_required": True,
        "official_sources": sources,
        "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
        "staleness_warning": get_staleness_warning(),
    }


def build_portal_entry_guide(
    *,
    scenario: str = "monthly_contribution",
    relevant_income_hkd: Optional[object] = None,
    regime: str = "regular_monthly",
    is_new_hire: bool = False,
    start_date: Optional[str] = None,
    period: Optional[str] = None,
    wage_period_days: Optional[int] = None,
    working_days: int = 1,
    income_breakdown: Optional[Dict[str, Any]] = None,
    er_voluntary_hkd: Optional[object] = None,
    er_voluntary_rate_pct: Optional[object] = None,
    ee_voluntary_hkd: Optional[object] = None,
    ee_voluntary_rate_pct: Optional[object] = None,
    payment_date: Optional[str] = None,
    termination_date: Optional[str] = None,
    as_of_date: Optional[str] = None,
    age: Optional[int] = None,
    employee_category: str = "regular",
    scheme_type: str = "master_trust",
    is_domestic_helper: bool = False,
    expected_duration_days: Optional[int] = None,
    overseas_visa_months: Optional[int] = None,
    has_overseas_retirement_scheme: bool = False,
) -> Dict[str, Any]:
    """Build a structured, source-pinned manual eMPF Portal entry checklist & copyable field map."""
    sc = (scenario or "monthly_contribution").strip().lower()
    if sc == "monthly_contribution":
        return _build_monthly_contribution_guide(
            relevant_income_hkd=relevant_income_hkd,
            regime=regime,
            is_new_hire=is_new_hire,
            start_date=start_date,
            period=period,
            wage_period_days=wage_period_days,
            working_days=working_days,
            income_breakdown=income_breakdown,
            er_voluntary_hkd=er_voluntary_hkd,
            er_voluntary_rate_pct=er_voluntary_rate_pct,
            ee_voluntary_hkd=ee_voluntary_hkd,
            ee_voluntary_rate_pct=ee_voluntary_rate_pct,
            payment_date=payment_date,
        )
    if sc == "new_hire_enrolment":
        return _build_new_hire_guide(
            start_date=start_date,
            age=age,
            as_of_date=as_of_date,
            period=period,
            employee_category=employee_category,
            scheme_type=scheme_type,
            is_domestic_helper=is_domestic_helper,
            expected_duration_days=expected_duration_days,
            overseas_visa_months=overseas_visa_months,
            has_overseas_retirement_scheme=has_overseas_retirement_scheme,
        )
    if sc == "employee_termination":
        return _build_termination_guide(
            start_date=start_date,
            termination_date=termination_date,
            scheme_type=scheme_type,
            employee_category=employee_category,
        )
    raise ValueError(
        f"Unsupported scenario '{scenario}'. Supported: {sorted(PORTAL_SCENARIOS)}"
    )
