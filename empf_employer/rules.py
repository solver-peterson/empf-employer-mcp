"""Deterministic Hong Kong MPF statutory calculation & lifecycle rules.

All monetary calculations use exact Decimal arithmetic with ROUND_HALF_UP.
Every statutory figure is pinned to public MPFA / Hong Kong eLegislation (Cap. 485 & Cap. 57)
and Labour Department pages verified as of STATUTORY_BASIS_AS_OF.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

from .models import (
    ContributionResult,
    EnrolmentEvaluation,
    HolidayEvaluation,
    TerminationEvaluation,
)

STATUTORY_BASIS_AS_OF = "2026-12-26"
STATUTORY_STALENESS_THRESHOLD_DAYS = 180

# Cap. 485 Schedules 2 & 3 (Monthly Regular Employees)
MIN_RELEVANT_INCOME = Decimal("7100.00")
MAX_RELEVANT_INCOME = Decimal("30000.00")
STATUTORY_RATE = Decimal("0.05")
MAX_MANDATORY_CONTRIBUTION = Decimal("1500.00")

# Cap. 485 Schedules 2 & 3 (Non-Monthly / Daily-rated Regular Employees)
DAILY_MIN_RELEVANT_INCOME = Decimal("280.00")
DAILY_MAX_RELEVANT_INCOME = Decimal("1000.00")

# Self-Employed Persons (SEP) Yearly Statutory Thresholds
YEARLY_MIN_RELEVANT_INCOME = Decimal("85200.00")
YEARLY_MAX_RELEVANT_INCOME = Decimal("360000.00")
YEARLY_MAX_MANDATORY_CONTRIBUTION = Decimal("18000.00")

# MPFA Official Industry Schemes Daily Contribution Scale (Catering & Construction Casual Employees)
# Format: (upper_exclusive_bound_or_None, employer_daily_hkd, employee_daily_hkd, band_label)
INDUSTRY_SCHEME_CASUAL_SCALE: Tuple[Tuple[Optional[Decimal], Decimal, Decimal, str], ...] = (
    (Decimal("280.00"), Decimal("10.00"), Decimal("0.00"), "casual_below_280"),
    (Decimal("350.00"), Decimal("15.00"), Decimal("15.00"), "casual_280_to_349"),
    (Decimal("450.00"), Decimal("20.00"), Decimal("20.00"), "casual_350_to_449"),
    (Decimal("550.00"), Decimal("25.00"), Decimal("25.00"), "casual_450_to_549"),
    (Decimal("650.00"), Decimal("30.00"), Decimal("30.00"), "casual_550_to_649"),
    (Decimal("750.00"), Decimal("35.00"), Decimal("35.00"), "casual_650_to_749"),
    (Decimal("850.00"), Decimal("40.00"), Decimal("40.00"), "casual_750_to_849"),
    (Decimal("950.00"), Decimal("45.00"), Decimal("45.00"), "casual_850_to_949"),
    (None, Decimal("50.00"), Decimal("50.00"), "casual_950_or_more_capped"),
)

# Abolition of MPF Offsetting Arrangement transition date (Cap. 57 / Labour Department)
OFFSETTING_TRANSITION_DATE = date(2025, 5, 1)

SUPPORTED_REGIMES = frozenset(
    {
        "regular_monthly",
        "regular_non_monthly",
        "self_employed_monthly",
        "self_employed_yearly",
        "casual_industry",
    }
)
VALID_STATUSES = frozenset({"N", "E", "T"})
PERIOD_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_CURRENCY_PREFIX_RE = re.compile(r"^(?:hkd|hk\$|\$)\s*", re.IGNORECASE)

# Statutory surcharge & employer tax deduction cap
SURCHARGE_RATE = Decimal("0.05")
EMPLOYER_TAX_DEDUCTION_CAP_PCT = Decimal("15.00")

# Verified GovHK gazetted General Holidays (2025–2027): date -> (en_name, zh_hant_name)
HK_PUBLIC_HOLIDAYS: Dict[date, Tuple[str, str]] = {
    # 2025
    date(2025, 1, 1): ("New Year's Day", "一月一日"),
    date(2025, 1, 29): ("Lunar New Year's Day", "農曆年初一"),
    date(2025, 1, 30): ("The second day of Lunar New Year", "農曆年初二"),
    date(2025, 1, 31): ("The third day of Lunar New Year", "農曆年初三"),
    date(2025, 4, 4): ("Ching Ming Festival", "清明節"),
    date(2025, 4, 18): ("Good Friday", "耶穌受難節"),
    date(2025, 4, 19): ("The day following Good Friday", "耶穌受難節翌日"),
    date(2025, 4, 21): ("Easter Monday", "復活節星期一"),
    date(2025, 5, 1): ("Labour Day", "勞動節"),
    date(2025, 5, 5): ("The Birthday of the Buddha", "佛誕"),
    date(2025, 5, 31): ("Tuen Ng Festival", "端午節"),
    date(2025, 7, 1): ("HKSAR Establishment Day", "香港特別行政區成立紀念日"),
    date(2025, 10, 1): ("National Day", "國慶日"),
    date(2025, 10, 7): ("The day following Mid-Autumn Festival", "中秋節翌日"),
    date(2025, 10, 29): ("Chung Yeung Festival", "重陽節"),
    date(2025, 12, 25): ("Christmas Day", "聖誕節"),
    date(2025, 12, 26): ("The first weekday after Christmas Day", "聖誕節後第一個周日"),
    # 2026
    date(2026, 1, 1): ("New Year's Day", "一月一日"),
    date(2026, 2, 17): ("Lunar New Year's Day", "農曆年初一"),
    date(2026, 2, 18): ("The second day of Lunar New Year", "農曆年初二"),
    date(2026, 2, 19): ("The third day of Lunar New Year", "農曆年初三"),
    date(2026, 4, 3): ("Good Friday", "耶穌受難節"),
    date(2026, 4, 4): ("The day following Good Friday", "耶穌受難節翌日"),
    date(2026, 4, 6): ("The day following Ching Ming Festival", "清明節翌日"),
    date(2026, 4, 7): ("The day following Easter Monday", "復活節星期一翌日"),
    date(2026, 5, 1): ("Labour Day", "勞動節"),
    date(2026, 5, 25): ("The day following the Birthday of the Buddha", "佛誕翌日"),
    date(2026, 6, 19): ("Tuen Ng Festival", "端午節"),
    date(2026, 7, 1): ("HKSAR Establishment Day", "香港特別行政區成立紀念日"),
    date(2026, 9, 26): ("The day following Mid-Autumn Festival", "中秋節翌日"),
    date(2026, 10, 1): ("National Day", "國慶日"),
    date(2026, 10, 19): ("The day following Chung Yeung Festival", "重陽節翌日"),
    date(2026, 12, 25): ("Christmas Day", "聖誕節"),
    date(2026, 12, 26): ("The first weekday after Christmas Day", "聖誕節後第一個周日"),
    # 2027
    date(2027, 1, 1): ("New Year's Day", "一月一日"),
    date(2027, 2, 6): ("Lunar New Year's Day", "農曆年初一"),
    date(2027, 2, 8): ("The third day of Lunar New Year", "農曆年初三"),
    date(2027, 2, 9): ("The fourth day of Lunar New Year", "農曆年初四"),
    date(2027, 3, 26): ("Good Friday", "耶穌受難節"),
    date(2027, 3, 27): ("The day following Good Friday", "耶穌受難節翌日"),
    date(2027, 3, 29): ("Easter Monday", "復活節星期一"),
    date(2027, 4, 5): ("Ching Ming Festival", "清明節"),
    date(2027, 5, 1): ("Labour Day", "勞動節"),
    date(2027, 5, 13): ("The Birthday of the Buddha", "佛誕"),
    date(2027, 6, 9): ("Tuen Ng Festival", "端午節"),
    date(2027, 7, 1): ("HKSAR Establishment Day", "香港特別行政區成立紀念日"),
    date(2027, 9, 16): ("The day following Mid-Autumn Festival", "中秋節翌日"),
    date(2027, 10, 1): ("National Day", "國慶日"),
    date(2027, 10, 8): ("Chung Yeung Festival", "重陽節"),
    date(2027, 12, 25): ("Christmas Day", "聖誕節"),
    date(2027, 12, 27): ("The first weekday after Christmas Day", "聖誕節後第一個周日"),
}

URL_MPFA_EMPLOYEES = "https://www.mpfa.org.hk/en/mpf-system/mandatory-contributions/employees"
URL_MPFA_SEP = "https://www.mpfa.org.hk/en/mpf-system/mandatory-contributions/self-employed-persons"
URL_MPFA_INDUSTRY = "https://www.mpfa.org.hk/en/mpf-system/types-of-mpf-schemes/industry-schemes"
URL_MPFA_OFFSETTING = "https://www.mpfa.org.hk/en/mpf-system/long-service-and-severance-payments"
URL_MPFA_EMPLOYER_FAQ = "https://www.mpfa.org.hk/en/info-centre/faq/employer/mpf-employer"
URL_LABOUR_ABOLITION = "https://www.op.labour.gov.hk/en/what-is-abolition.html"
URL_LABOUR_EASYCAL_TC = "https://www.op.labour.gov.hk/tc/calculator.html"
URL_LABOUR_EASYCAL_EN = "https://www.op.labour.gov.hk/en/calculator.html"
URL_LABOUR_EASYCAL_SC = "https://www.op.labour.gov.hk/sc/calculator.html"
URL_OFFSETTING_SUBSIDY_TC = "https://www.offsettingsubsidy.gov.hk/tc/"
URL_CAP485 = "https://www.elegislation.gov.hk/hk/cap485"
URL_CAP57 = "https://www.elegislation.gov.hk/hk/cap57"


def get_staleness_warning(
    *,
    today: Optional[date] = None,
    basis_as_of: str = STATUTORY_BASIS_AS_OF,
    max_age_days: int = STATUTORY_STALENESS_THRESHOLD_DAYS,
) -> Optional[str]:
    """Return an offline advisory warning if the embedded statutory basis is older than max_age_days."""
    ref_day = today or date.today()
    try:
        basis_dt = date.fromisoformat(basis_as_of)
    except ValueError:
        return "Unable to verify statutory basis date; check latest MPFA announcements before filing."
    age_days = (ref_day - basis_dt).days
    if age_days > max_age_days:
        return (
            f"Local statutory basis date ({basis_as_of}) is {age_days} days old (>{max_age_days} days). "
            "Please update empf-employer-mcp and verify current MPFA / Cap. 485 limits before filing."
        )
    return None


def round_hkd(amount: Decimal) -> Decimal:
    """Round a Decimal amount half-up to 2 decimal places (HKD cents)."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_hkd(raw: object) -> Optional[Decimal]:
    """Parse a HKD string/number into rounded Decimal, returning None for empty or invalid."""
    if raw is None:
        return None
    cleaned = str(raw).strip()
    cleaned = _CURRENCY_PREFIX_RE.sub("", cleaned).replace(",", "").strip()
    if cleaned == "":
        return None
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    return round_hkd(dec)


def parse_iso_date(raw: str) -> Optional[date]:
    """Parse strict YYYY-MM-DD calendar date (rejects invalid calendar dates like 2026-02-31)."""
    text = (raw or "").strip()
    if not text or len(text) != 10:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_period(period: str) -> Tuple[int, int]:
    """Parse YYYY-MM contribution period into (year, month) or raise ValueError."""
    match = PERIOD_RE.match((period or "").strip())
    if not match:
        raise ValueError(f"Invalid period '{period}' (expected YYYY-MM)")
    return int(match.group(1)), int(match.group(2))


def period_bounds(period: str) -> Tuple[date, date]:
    """Return inclusive (first_day, last_day) of a YYYY-MM calendar contribution period."""
    year, month = parse_period(period)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def next_period(year: int, month: int) -> str:
    """Return the next YYYY-MM calendar period."""
    if month == 12:
        return f"{year + 1:04d}-01"
    return f"{year:04d}-{month + 1:02d}"


def shift_to_next_hk_business_day(target: date) -> Tuple[date, List[Tuple[str, str]]]:
    """Shift a date forward past Saturdays, Sundays, and gazetted HK general holidays (2025-2027)."""
    cur = target
    reasons: List[Tuple[str, str]] = []
    while True:
        wd = cur.weekday()
        if wd == 5:
            reasons.append((f"{cur.isoformat()} is a Saturday", f"{cur.isoformat()} 為星期六"))
            cur += timedelta(days=1)
        elif wd == 6:
            reasons.append((f"{cur.isoformat()} is a Sunday", f"{cur.isoformat()} 為星期日"))
            cur += timedelta(days=1)
        elif cur in HK_PUBLIC_HOLIDAYS:
            en_name, zh_name = HK_PUBLIC_HOLIDAYS[cur]
            reasons.append((f"{cur.isoformat()} is {en_name}", f"{cur.isoformat()} 為{zh_name}"))
            cur += timedelta(days=1)
        else:
            break
    return cur, reasons


def next_contribution_due_date(period: str) -> Tuple[str, Optional[str]]:
    """Return (nominal YYYY-MM-10 due date, optional weekend/HK-holiday shift advisory note)."""
    year, month = parse_period(period)
    due_year, due_month = (year + 1, 1) if month == 12 else (year, month + 1)
    due = date(due_year, due_month, 10)
    shifted, reasons = shift_to_next_hk_business_day(due)
    if shifted != due:
        reason_text = "; ".join(en for en, _zh in reasons)
        return (
            due.isoformat(),
            f"{reason_text}; statutory due date shifts to at least {shifted.isoformat()} (verify gale / black rainstorm warnings).",
        )
    return due.isoformat(), None


def resolve_contribution_due_date(
    period: str,
    *,
    start_date: Optional[date] = None,
    regime: str = "regular_monthly",
) -> Dict[str, Any]:
    """Resolve both standard period due date and new-hire 60-day first-contribution due date.

    Per MPFA rules, for regular monthly employees, the first-time contribution deadline falls on
    the 10th day of the month AFTER the calendar month containing the 60th day of employment.
    """
    std_nominal_iso, _ = next_contribution_due_date(period)
    std_nominal = date.fromisoformat(std_nominal_iso)
    std_effective, std_reasons = shift_to_next_hk_business_day(std_nominal)

    reg = (regime or "regular_monthly").strip().lower()
    is_grace = False
    day_60_date: Optional[date] = None
    eff_nominal = std_nominal
    eff_date = std_effective
    eff_reasons = std_reasons

    if reg == "regular_monthly" and start_date is not None:
        day_60_date = start_date + timedelta(days=59)
        day_60_period = f"{day_60_date.year:04d}-{day_60_date.month:02d}"
        if period <= day_60_period:
            is_grace = True
            grace_nominal_iso, _ = next_contribution_due_date(day_60_period)
            eff_nominal = date.fromisoformat(grace_nominal_iso)
            eff_date, eff_reasons = shift_to_next_hk_business_day(eff_nominal)

    reasons_en = [en for en, _zh in eff_reasons]
    reasons_zh = [zh for _en, zh in eff_reasons]

    note_en: Optional[str] = None
    note_zh_hant: Optional[str] = None
    note_zh_hans: Optional[str] = None
    if is_grace and day_60_date is not None:
        shift_en = f" (shifted to {eff_date.isoformat()} due to {'; '.join(reasons_en)})" if eff_date != eff_nominal else ""
        shift_zh = f"（因{'、'.join(reasons_zh)}，順延至 {eff_date.isoformat()}）" if eff_date != eff_nominal else ""
        note_en = (
            f"New-hire first contribution grace applies: 60th employment day is {day_60_date.isoformat()}; "
            f"first contribution is due by {eff_date.isoformat()}{shift_en} "
            f"(standard {period} due date for existing staff is {std_effective.isoformat()})."
        )
        note_zh_hant = (
            f"適用新員工首次供款寬限：第 60 日為 {day_60_date.isoformat()}，首次供款最遲可於 {eff_date.isoformat()} 前繳交{shift_zh}"
            f"（一般現職員工 {period} 供款日為 {std_effective.isoformat()}）。"
        )
        note_zh_hans = (
            f"适用新员工首次供款宽限：第 60 日为 {day_60_date.isoformat()}，首次供款最迟可于 {eff_date.isoformat()} 前缴交{shift_zh}"
            f"（一般现职员工 {period} 供款日为 {std_effective.isoformat()}）。"
        )
    elif eff_date != eff_nominal:
        note_en = f"{'; '.join(reasons_en)}; statutory due date shifts to {eff_date.isoformat()}."
        note_zh_hant = f"{'、'.join(reasons_zh)}，法定供款截止日順延至 {eff_date.isoformat()}。"
        note_zh_hans = f"{'、'.join(reasons_zh)}，法定供款截止日顺延至 {eff_date.isoformat()}。"

    return {
        "nominal_due_date": eff_nominal.isoformat(),
        "effective_due_date": eff_date.isoformat(),
        "standard_nominal_due_date": std_nominal.isoformat(),
        "standard_effective_due_date": std_effective.isoformat(),
        "is_first_contribution_grace": is_grace,
        "day_60_date": day_60_date.isoformat() if day_60_date else None,
        "shifted": eff_date != eff_nominal,
        "shift_reasons_en": reasons_en,
        "shift_reasons_zh_hant": reasons_zh,
        "note_en": note_en,
        "note_zh_hant": note_zh_hant,
        "note_zh_hans": note_zh_hans,
    }


def _parse_non_negative_decimal(raw: Any, name: str) -> Decimal:
    if raw is None or str(raw).strip() == "":
        return Decimal("0.00")
    dec = parse_hkd(raw)
    if dec is None or dec < Decimal("0.00"):
        raise ValueError(f"{name} must be a non-negative decimal")
    return dec


def calculate_voluntary_contributions(
    relevant_income: Decimal,
    *,
    er_voluntary_hkd: Optional[object] = None,
    er_voluntary_rate_pct: Optional[object] = None,
    ee_voluntary_hkd: Optional[object] = None,
    ee_voluntary_rate_pct: Optional[object] = None,
    er_mandatory_hkd: Decimal = Decimal("0.00"),
) -> Dict[str, Any]:
    """Calculate uncapped Employer/Employee Voluntary Contributions (ERVC/EEVC)."""
    income = round_hkd(relevant_income)
    er_fixed = _parse_non_negative_decimal(er_voluntary_hkd, "er_voluntary_hkd")
    er_pct = _parse_non_negative_decimal(er_voluntary_rate_pct, "er_voluntary_rate_pct")
    ee_fixed = _parse_non_negative_decimal(ee_voluntary_hkd, "ee_voluntary_hkd")
    ee_pct = _parse_non_negative_decimal(ee_voluntary_rate_pct, "ee_voluntary_rate_pct")

    if er_fixed > 0 and er_pct > 0:
        raise ValueError("Provide either er_voluntary_hkd or er_voluntary_rate_pct, not both.")
    if ee_fixed > 0 and ee_pct > 0:
        raise ValueError("Provide either ee_voluntary_hkd or ee_voluntary_rate_pct, not both.")

    er_vol = round_hkd(income * er_pct / Decimal("100")) if er_pct > 0 else er_fixed
    ee_vol = round_hkd(income * ee_pct / Decimal("100")) if ee_pct > 0 else ee_fixed
    total_vol = er_vol + ee_vol

    total_er = round_hkd(er_mandatory_hkd) + er_vol
    tax_cap_amount = round_hkd(income * EMPLOYER_TAX_DEDUCTION_CAP_PCT / Decimal("100"))
    exceeds_tax_cap = income > 0 and total_er > tax_cap_amount

    return {
        "employer_voluntary_hkd": f"{er_vol:.2f}",
        "employee_voluntary_hkd": f"{ee_vol:.2f}",
        "total_voluntary_hkd": f"{total_vol:.2f}",
        "employer_voluntary_rate_pct": f"{er_pct:.2f}" if er_pct > 0 else None,
        "employee_voluntary_rate_pct": f"{ee_pct:.2f}" if ee_pct > 0 else None,
        "employer_tax_cap_15pct_hkd": f"{tax_cap_amount:.2f}",
        "exceeds_15pct_tax_deduction_cap": exceeds_tax_cap,
    }


def evaluate_late_payment_surcharge(
    *,
    mandatory_total: Decimal,
    effective_due_date: date,
    payment_date: date,
    voluntary_total: Decimal = Decimal("0.00"),
) -> Dict[str, Any]:
    """Compute statutory 5% MPF default surcharge on late MANDATORY contributions only."""
    mand = round_hkd(mandatory_total)
    vol = round_hkd(voluntary_total)
    days_late = (payment_date - effective_due_date).days
    is_late = days_late > 0 and mand > Decimal("0.00")
    surcharge = round_hkd(mand * SURCHARGE_RATE) if is_late else Decimal("0.00")
    total_payable = mand + vol + surcharge

    if is_late:
        note_en = (
            f"Payment is {days_late} day(s) past {effective_due_date.isoformat()}. "
            f"Statutory 5% surcharge applies to defaulted mandatory contributions (HK${surcharge:.2f}); "
            "the full surcharge goes into the affected employee's MPF account. "
            "Voluntary contributions are excluded from the statutory 5% surcharge. "
            "Persistent default may trigger MPFA financial penalties (HK$5,000 or 10%, whichever is greater)."
        )
        note_zh_hant = (
            f"繳款日期逾期 {days_late} 日（法定截止日 {effective_due_date.isoformat()}）。"
            f"須就欠繳之強制性供款加付 5% 法定附加費（HK$ {surcharge:.2f}），全數撥入受影響僱員之強積金帳戶；"
            "自願性供款不計算 5% 法定附加費。如持續拖欠，積金局亦可徵收罰款（$5,000 或欠款 10%，以較高者為準）。"
        )
        note_zh_hans = (
            f"缴款日期逾期 {days_late} 日（法定截止日 {effective_due_date.isoformat()}）。"
            f"须就欠缴之强制性供款加付 5% 法定附加费（HK$ {surcharge:.2f}），全数拨入受影响雇员之强积金账户；"
            "自愿性供款不计算 5% 法定附加费。如持续拖欠，积金局亦可征收罚款（$5,000 或欠款 10%，以较高者为准）。"
        )
    else:
        note_en = f"Payment on {payment_date.isoformat()} is on time (due {effective_due_date.isoformat()}); no late surcharge."
        note_zh_hant = f"預計於 {payment_date.isoformat()} 繳款，符合法定截止日（{effective_due_date.isoformat()}），無須繳交附加費。"
        note_zh_hans = f"预计于 {payment_date.isoformat()} 缴款，符合法定截止日（{effective_due_date.isoformat()}），无须缴交附加费。"

    return {
        "effective_due_date": effective_due_date.isoformat(),
        "payment_date": payment_date.isoformat(),
        "is_late": is_late,
        "days_late": max(0, days_late),
        "surcharge_rate_pct": "5.00",
        "surcharge_hkd": f"{surcharge:.2f}",
        "total_payable_with_surcharge_hkd": f"{total_payable:.2f}",
        "note_en": note_en,
        "note_zh_hant": note_zh_hant,
        "note_zh_hans": note_zh_hans,
    }


_INCLUDED_INCOME_KEYS: Tuple[str, ...] = (
    "base_salary",
    "commission",
    "bonus",
    "allowances",
    "overtime_pay",
    "leave_pay",
)
_EXCLUDED_INCOME_KEYS: Tuple[str, ...] = (
    "payment_in_lieu_of_notice",
    "severance_payment",
    "long_service_payment",
)


def compute_relevant_income_breakdown(items: Dict[str, Any]) -> Dict[str, Any]:
    """Sum included Relevant Income items and explicitly track excluded termination payouts."""
    included_total = Decimal("0.00")
    excluded_total = Decimal("0.00")
    included_items: Dict[str, str] = {}
    excluded_items: Dict[str, str] = {}

    for key in _INCLUDED_INCOME_KEYS:
        amt = _parse_non_negative_decimal(items.get(key), key)
        included_items[key] = f"{amt:.2f}"
        included_total += amt

    for key in _EXCLUDED_INCOME_KEYS:
        amt = _parse_non_negative_decimal(items.get(key), key)
        excluded_items[key] = f"{amt:.2f}"
        excluded_total += amt

    return {
        "relevant_income_hkd": f"{round_hkd(included_total):.2f}",
        "included_total_hkd": f"{round_hkd(included_total):.2f}",
        "excluded_total_hkd": f"{round_hkd(excluded_total):.2f}",
        "included_items": included_items,
        "excluded_items": excluded_items,
    }


def evaluate_new_hire_holiday(
    start_date: date,
    period: Optional[str] = None,
) -> HolidayEvaluation:
    """Evaluate the 30-day employee mandatory contribution holiday for calendar-month wage cycles."""
    day_30 = start_date + timedelta(days=29)
    first_ee_period = next_period(day_30.year, day_30.month)

    ee_exempt: Optional[bool] = None
    if period is not None:
        parse_period(period)
        ee_exempt = period < first_ee_period

    note = (
        f"Calendar-month cycle estimate: 30th day is {day_30.isoformat()}; "
        f"employee mandatory contribution starts from {first_ee_period} "
        "(employer contributes from Day 1; verify manually if wage cycle is non-calendar)."
    )
    return HolidayEvaluation(
        start_date=start_date,
        day_30_date=day_30,
        first_calendar_ee_period=first_ee_period,
        period=period,
        ee_exempt_for_calendar_period=ee_exempt,
        note=note,
    )


def calculate_monthly_mandatory(
    relevant_income: Decimal,
    *,
    is_new_hire: bool = False,
    start_date: Optional[date] = None,
    period: Optional[str] = None,
) -> ContributionResult:
    """Calculate statutory ERMC/EEMC for a standard monthly-paid regular employee."""
    income = round_hkd(relevant_income)
    if income < Decimal("0.00"):
        raise ValueError("relevant_income must be >= 0")

    er = min(round_hkd(income * STATUTORY_RATE), MAX_MANDATORY_CONTRIBUTION)
    if income < MIN_RELEVANT_INCOME:
        ee = Decimal("0.00")
        band = "below_min_threshold"
    elif income > MAX_RELEVANT_INCOME:
        ee = MAX_MANDATORY_CONTRIBUTION
        band = "capped_above_max_threshold"
    else:
        ee = min(round_hkd(income * STATUTORY_RATE), MAX_MANDATORY_CONTRIBUTION)
        band = "standard_5_percent"

    notes = [
        f"Monthly statutory thresholds (Cap. 485): min HK${MIN_RELEVANT_INCOME}, "
        f"max HK${MAX_RELEVANT_INCOME}, cap HK${MAX_MANDATORY_CONTRIBUTION}.",
        "Reference calculation only — verify latest MPFA/Cap. 485 announcements before filing.",
    ]

    holiday_eval: Optional[HolidayEvaluation] = None
    if start_date is not None:
        holiday_eval = evaluate_new_hire_holiday(start_date, period=period)
        notes.append(holiday_eval.note)
        if holiday_eval.ee_exempt_for_calendar_period is True:
            ee = Decimal("0.00")
            band = "new_hire_contribution_holiday"
    elif is_new_hire:
        notes.append(
            "New regular employee: verify the 30-day employee mandatory contribution holiday "
            "manually (employer contributes from Day 1; provide start_date + period for calendar-month check)."
        )

    return ContributionResult(
        relevant_income=income,
        employer_mandatory=er,
        employee_mandatory=ee,
        band=band,
        regime="regular_monthly",
        holiday=holiday_eval,
        notes=tuple(notes),
        official_sources=(URL_MPFA_EMPLOYEES, URL_CAP485),
        statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
    )


def calculate_non_monthly_mandatory(
    relevant_income: Decimal,
    wage_period_days: int,
) -> ContributionResult:
    """Calculate statutory ERMC/EEMC for a non-monthly regular employee ($280/$1,000 x days)."""
    if not isinstance(wage_period_days, int) or isinstance(wage_period_days, bool) or wage_period_days < 1:
        raise ValueError("wage_period_days must be an integer >= 1")
    income = round_hkd(relevant_income)
    if income < Decimal("0.00"):
        raise ValueError("relevant_income must be >= 0")

    days_dec = Decimal(wage_period_days)
    min_level = round_hkd(DAILY_MIN_RELEVANT_INCOME * days_dec)
    max_level = round_hkd(DAILY_MAX_RELEVANT_INCOME * days_dec)
    max_cap = round_hkd(max_level * STATUTORY_RATE)

    er = min(round_hkd(income * STATUTORY_RATE), max_cap)
    if income < min_level:
        ee = Decimal("0.00")
        band = "non_monthly_below_min"
    elif income > max_level:
        ee = max_cap
        band = "non_monthly_capped"
    else:
        ee = min(round_hkd(income * STATUTORY_RATE), max_cap)
        band = "non_monthly_standard_5_percent"

    notes = (
        f"Non-monthly regular employee ({wage_period_days} day(s)): min HK${min_level} "
        f"($280 x {wage_period_days}), max HK${max_level} ($1,000 x {wage_period_days}), cap HK${max_cap} each.",
        "For catering/construction casual employees under Industry Schemes, use regime='casual_industry' instead.",
        "Reference calculation only — verify latest MPFA/Cap. 485 announcements before filing.",
    )
    return ContributionResult(
        relevant_income=income,
        employer_mandatory=er,
        employee_mandatory=ee,
        band=band,
        regime="regular_non_monthly",
        notes=notes,
        official_sources=(URL_MPFA_EMPLOYEES, URL_CAP485),
        statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
    )


def calculate_self_employed_mandatory(
    relevant_income: Decimal,
    *,
    cycle: str = "monthly",
) -> ContributionResult:
    """Calculate statutory mandatory contribution for a Self-Employed Person (sole proprietor/partner).

    SEP pays one 5% contribution personally (returned in employee_mandatory; employer_mandatory = 0.00).
    """
    income = round_hkd(relevant_income)
    if income < Decimal("0.00"):
        raise ValueError("relevant_income must be >= 0")

    cycle_norm = (cycle or "").strip().lower()
    if cycle_norm == "monthly":
        min_level = MIN_RELEVANT_INCOME
        max_level = MAX_RELEVANT_INCOME
        cap = MAX_MANDATORY_CONTRIBUTION
        regime = "self_employed_monthly"
    elif cycle_norm == "yearly":
        min_level = YEARLY_MIN_RELEVANT_INCOME
        max_level = YEARLY_MAX_RELEVANT_INCOME
        cap = YEARLY_MAX_MANDATORY_CONTRIBUTION
        regime = "self_employed_yearly"
    else:
        raise ValueError("cycle must be 'monthly' or 'yearly'")

    if income < min_level:
        sep_contrib = Decimal("0.00")
        band = f"sep_{cycle_norm}_below_min_exempt"
    elif income > max_level:
        sep_contrib = cap
        band = f"sep_{cycle_norm}_capped"
    else:
        sep_contrib = min(round_hkd(income * STATUTORY_RATE), cap)
        band = f"sep_{cycle_norm}_standard_5_percent"

    notes = (
        f"Self-Employed Person ({cycle_norm}): min HK${min_level}, max HK${max_level}, cap HK${cap}.",
        "Sole proprietors and partners aged 18-64 must enrol within 60 days even when income is below the minimum level.",
        "Limited company executive directors are employees (use regular_monthly), NOT self-employed persons.",
        "Reference calculation only — verify latest MPFA/Cap. 485 announcements before filing.",
    )
    return ContributionResult(
        relevant_income=income,
        employer_mandatory=Decimal("0.00"),
        employee_mandatory=sep_contrib,
        band=band,
        regime=regime,
        notes=notes,
        official_sources=(URL_MPFA_SEP, URL_CAP485),
        statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
    )


def calculate_casual_industry_mandatory(
    relevant_income: Decimal,
    *,
    working_days: int = 1,
) -> ContributionResult:
    """Calculate mandatory contributions for Industry Scheme casual employees (Catering & Construction).

    Uses the official MPFA 9-band Daily Contribution Scale ($10-$50).
    For non-daily-rated casual employees (working_days > 1), computes average daily relevant income
    (`relevant_income / working_days`), looks up daily ER/EE from the scale, and multiplies by working_days.
    """
    if not isinstance(working_days, int) or isinstance(working_days, bool) or working_days < 1:
        raise ValueError("working_days must be an integer >= 1")
    income = round_hkd(relevant_income)
    if income < Decimal("0.00"):
        raise ValueError("relevant_income must be >= 0")

    avg_daily = income / Decimal(working_days)
    daily_er = Decimal("50.00")
    daily_ee = Decimal("50.00")
    band = "casual_950_or_more_capped"
    for upper_excl, er_amt, ee_amt, label in INDUSTRY_SCHEME_CASUAL_SCALE:
        if upper_excl is None or avg_daily < upper_excl:
            daily_er = er_amt
            daily_ee = ee_amt
            band = label
            break

    total_er = round_hkd(daily_er * Decimal(working_days))
    total_ee = round_hkd(daily_ee * Decimal(working_days))

    notes = (
        f"Industry Scheme casual employee (Catering/Construction): {working_days} working day(s), "
        f"average daily relevant income HK${round_hkd(avg_daily)}, daily scale ER HK${daily_er} / EE HK${daily_ee}.",
        "Casual employees have NO 30-day contribution holiday: both employer and employee contribute from Day 1.",
        "Applies ONLY to casual employees enrolled in an Industry Scheme (BCT/BEA Industry Scheme); Master Trust arrangements differ.",
        "Reference calculation only — verify latest MPFA Industry Schemes scale before filing.",
    )
    return ContributionResult(
        relevant_income=income,
        employer_mandatory=total_er,
        employee_mandatory=total_ee,
        band=band,
        regime="casual_industry",
        notes=notes,
        official_sources=(URL_MPFA_INDUSTRY, URL_CAP485),
        statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
    )


def calculate_mpf_by_regime(
    relevant_income: Decimal,
    *,
    regime: str = "regular_monthly",
    is_new_hire: bool = False,
    start_date: Optional[date] = None,
    period: Optional[str] = None,
    wage_period_days: Optional[int] = None,
    working_days: int = 1,
) -> ContributionResult:
    """Unified statutory MPF calculation router across all 5 supported HK MPF regimes."""
    reg = (regime or "regular_monthly").strip().lower()
    if reg == "regular_monthly":
        return calculate_monthly_mandatory(
            relevant_income,
            is_new_hire=is_new_hire,
            start_date=start_date,
            period=period,
        )
    if reg == "regular_non_monthly":
        if wage_period_days is None:
            raise ValueError("wage_period_days is required for regime='regular_non_monthly'")
        return calculate_non_monthly_mandatory(relevant_income, wage_period_days)
    if reg == "self_employed_monthly":
        return calculate_self_employed_mandatory(relevant_income, cycle="monthly")
    if reg == "self_employed_yearly":
        return calculate_self_employed_mandatory(relevant_income, cycle="yearly")
    if reg == "casual_industry":
        return calculate_casual_industry_mandatory(relevant_income, working_days=working_days)
    raise ValueError(f"Unsupported regime '{regime}'. Supported: {sorted(SUPPORTED_REGIMES)}")


def evaluate_new_hire_enrolment(
    start_date: date,
    *,
    age: Optional[int] = None,
    as_of_date: Optional[date] = None,
    period: Optional[str] = None,
    employee_category: str = "regular",  # "regular" | "casual" | "self_employed"
    scheme_type: str = "master_trust",   # "master_trust" | "industry_scheme" | "orso"
    is_domestic_helper: bool = False,
    expected_duration_days: Optional[int] = None,
    overseas_visa_months: Optional[int] = None,
    has_overseas_retirement_scheme: bool = False,
) -> EnrolmentEvaluation:
    """Evaluate HK MPF enrolment eligibility, 60-day statutory deadline, and scheme regime routing."""
    cat = (employee_category or "regular").strip().lower()
    scheme = (scheme_type or "master_trust").strip().lower()
    if cat not in {"regular", "casual", "self_employed"}:
        raise ValueError("employee_category must be 'regular', 'casual', or 'self_employed'")
    if scheme not in {"master_trust", "industry_scheme", "orso"}:
        raise ValueError("scheme_type must be 'master_trust', 'industry_scheme', or 'orso'")

    if scheme == "orso":
        return EnrolmentEvaluation(
            supported=False,
            enrolment_required=None,
            recommended_regime="unsupported_orso",
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=None,
            days_until_deadline=None,
            deadline_status="not_applicable",
            holiday=None,
            reasons=("ORSO schemes are governed under a separate ordinance outside eMPF and are NOT supported by this tool.",),
            checklist=("Consult your ORSO scheme administrator and MPFA ORSO guidelines directly.",),
            official_sources=(URL_MPFA_EMPLOYER_FAQ,),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    reasons: List[str] = []
    checklist: List[str] = []

    # Exemption checks
    if is_domestic_helper:
        return EnrolmentEvaluation(
            supported=True,
            enrolment_required=False,
            recommended_regime="exempt_domestic_helper",
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=None,
            days_until_deadline=None,
            deadline_status="not_applicable",
            holiday=None,
            reasons=("Domestic employees working in private households are statutorily exempt from MPF.",),
            checklist=("Verify employment is strictly domestic service in a private household.",),
            official_sources=(URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    if has_overseas_retirement_scheme:
        return EnrolmentEvaluation(
            supported=True,
            enrolment_required=False,
            recommended_regime="exempt_overseas_retirement_scheme",
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=None,
            days_until_deadline=None,
            deadline_status="not_applicable",
            holiday=None,
            reasons=(
                "Overseas expatriates entering Hong Kong for employment who are members of an overseas provident, pension, retirement, or superannuation scheme are exempt under Cap. 485 s.4(3).",
            ),
            checklist=(
                "Keep supporting proof of active membership in the overseas retirement scheme and Section 11 Immigration entry permit.",
                "If overseas scheme coverage ends while working in Hong Kong, enrol within 60 days.",
            ),
            official_sources=(URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    if overseas_visa_months is not None:
        if not isinstance(overseas_visa_months, int) or isinstance(overseas_visa_months, bool) or overseas_visa_months < 1:
            raise ValueError("overseas_visa_months must be an integer >= 1")
        if overseas_visa_months <= 13:
            return EnrolmentEvaluation(
                supported=True,
                enrolment_required=False,
                recommended_regime="exempt_overseas_13_months",
                scheme_type=scheme,
                employee_category=cat,
                start_date=start_date,
                enrolment_deadline=None,
                days_until_deadline=None,
                deadline_status="not_applicable",
                holiday=None,
                reasons=(
                    f"Expatriate with permitted immigration stay of {overseas_visa_months} month(s) (<= 13 months) is statutorily exempt under Cap. 485 s.4(3).",
                ),
                checklist=(
                    "Verify the 13-month limit against the Immigration Department visa/permit (NOT the employment contract length).",
                    "If the visa is later extended past 13 months total stay (without an overseas retirement scheme), enrolment becomes mandatory within 60 days after day 1 past 13 months.",
                ),
                official_sources=(URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
                statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
            )

    if age is not None and (age < 18 or age >= 65):
        return EnrolmentEvaluation(
            supported=True,
            enrolment_required=False,
            recommended_regime="exempt_age",
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=None,
            days_until_deadline=None,
            deadline_status="not_applicable",
            holiday=None,
            reasons=(f"Age {age} is outside the statutory MPF mandatory coverage band (18 to 64).",),
            checklist=("Monitor upcoming 18th birthday (if under 18); mandatory enrolment triggers when turning 18.",),
            official_sources=(URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    if cat == "casual":
        recommended = "casual_industry" if scheme == "industry_scheme" else "regular_non_monthly"
        reasons.append(
            "Casual employees (catering/construction, day-to-day or <60 days) require MPF coverage from Day 1 — NO 60-day threshold and NO 30-day contribution holiday."
        )
        if scheme == "industry_scheme":
            checklist.extend(
                [
                    "Ask employee for their Industry Scheme Casual Employee Card / account number.",
                    "Calculate contributions using the official MPFA Daily Contribution Scale ($10-$50).",
                    "Remit contributions on the next working day after payday (or within 10 days after contribution period per Industry Scheme option).",
                ]
            )
            sources = (URL_MPFA_INDUSTRY, URL_CAP485)
        else:
            checklist.append(
                "Note: enrolling a casual employee into a Master Trust Scheme uses different rules than Industry Schemes; verify with MPFA."
            )
            sources = (URL_MPFA_INDUSTRY, URL_MPFA_EMPLOYEES)

        return EnrolmentEvaluation(
            supported=True,
            enrolment_required=True,
            recommended_regime=recommended,
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=start_date,
            days_until_deadline=0 if as_of_date == start_date else ((start_date - as_of_date).days if as_of_date else None),
            deadline_status="day_1_required",
            holiday=None,
            reasons=tuple(reasons),
            checklist=tuple(checklist),
            official_sources=sources,
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    # Regular employee or self-employed: 60-day statutory rule
    if cat == "regular" and expected_duration_days is not None and expected_duration_days < 60:
        return EnrolmentEvaluation(
            supported=True,
            enrolment_required=False,
            recommended_regime="exempt_under_60_days",
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=None,
            days_until_deadline=None,
            deadline_status="not_applicable",
            holiday=None,
            reasons=(
                f"Expected continuous employment ({expected_duration_days} calendar days) is under 60 days for a non-casual regular employee.",
            ),
            checklist=(
                "If the contract is extended to 60 calendar days or more, enrolment becomes mandatory retroactively from Day 1.",
            ),
            official_sources=(URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    # 60th calendar day inclusive = start_date + 59 days
    deadline = start_date + timedelta(days=59)
    days_left: Optional[int] = None
    status_str = "on_track"
    if as_of_date is not None:
        days_left = (deadline - as_of_date).days
        if days_left < 0:
            status_str = "overdue"
        elif days_left <= 14:
            status_str = "due_soon"
        else:
            status_str = "on_track"

    if cat == "self_employed":
        reasons.append("Self-employed persons (sole proprietors/partners) aged 18-64 must enrol within 60 calendar days of becoming self-employed.")
        checklist.extend(
            [
                "Choose monthly ($7,100/$30,000) or yearly ($85,200/$360,000) contribution cycle.",
                "Enrol on eMPF even if projected relevant income is below the minimum threshold.",
            ]
        )
        return EnrolmentEvaluation(
            supported=True,
            enrolment_required=True,
            recommended_regime="self_employed_yearly",
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            enrolment_deadline=deadline,
            days_until_deadline=days_left,
            deadline_status=status_str,
            holiday=None,
            reasons=tuple(reasons),
            checklist=tuple(checklist),
            official_sources=(URL_MPFA_SEP, URL_CAP485),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    holiday = evaluate_new_hire_holiday(start_date, period=period)
    reasons.append(
        f"Regular employee (full-time or part-time >= 60 calendar days) must be enrolled on or before {deadline.isoformat()} (60th calendar day)."
    )
    reasons.append("Employer mandatory contributions (ERMC) apply from Day 1; employee has a 30-day + incomplete-period contribution holiday.")
    checklist.extend(
        [
            "Verify employee is not exempt (e.g., overseas expatriate <= 13 months or covered by overseas retirement scheme).",
            f"Submit enrolment on portal.empf.org.hk (or Bulk Upload status N) on or before {deadline.isoformat()}.",
            f"Calendar-month cycle: employee EEMC starts from {holiday.first_calendar_ee_period}; leave EEMC blank (not 0) during holiday if required by your active eMPF template.",
        ]
    )

    return EnrolmentEvaluation(
        supported=True,
        enrolment_required=True,
        recommended_regime="regular_monthly",
        scheme_type=scheme,
        employee_category=cat,
        start_date=start_date,
        enrolment_deadline=deadline,
        days_until_deadline=days_left,
        deadline_status=status_str,
        holiday=holiday,
        reasons=tuple(reasons),
        checklist=tuple(checklist),
        official_sources=(URL_MPFA_EMPLOYEES, URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
        statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
    )


def evaluate_employee_termination(
    start_date: date,
    termination_date: date,
    *,
    scheme_type: str = "master_trust",
    employee_category: str = "regular",
) -> TerminationEvaluation:
    """Evaluate termination reporting deadline, final pay exclusions, and 2025-05-01 offsetting rules."""
    if termination_date < start_date:
        raise ValueError("termination_date cannot be earlier than start_date")

    scheme = (scheme_type or "master_trust").strip().lower()
    cat = (employee_category or "regular").strip().lower()
    if scheme not in {"master_trust", "industry_scheme", "orso"}:
        raise ValueError("scheme_type must be 'master_trust', 'industry_scheme', or 'orso'")
    if cat not in {"regular", "casual"}:
        raise ValueError("employee_category must be 'regular' or 'casual'")

    if scheme == "orso":
        return TerminationEvaluation(
            supported=False,
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            termination_date=termination_date,
            reporting_required_to_empf=False,
            reporting_deadline=None,
            reporting_deadline_note=None,
            offsetting_transition_status="not_supported",
            offsetting_summary="ORSO schemes are outside eMPF scope; check Cap. 57 abolition rules with your ORSO administrator.",
            final_pay_exclusions=(),
            checklist=("Consult your ORSO scheme administrator directly.",),
            official_sources=(URL_LABOUR_ABOLITION, URL_CAP57),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    employment_days = (termination_date - start_date).days + 1
    if scheme != "orso" and cat == "regular" and employment_days < 60:
        return TerminationEvaluation(
            supported=True,
            scheme_type=scheme,
            employee_category=cat,
            start_date=start_date,
            termination_date=termination_date,
            reporting_required_to_empf=False,
            reporting_deadline=None,
            reporting_deadline_note=(
                f"Regular employee served {employment_days} calendar day(s) (< 60 days): no mandatory MPF is payable by either employer or employee, and no eMPF termination notice is needed unless previously enrolled."
            ),
            offsetting_transition_status="under_60_days_exempt",
            offsetting_summary=(
                f"Total continuous employment is {employment_days} calendar day(s), below the 60-day threshold for regular employees. "
                "Neither employer nor employee owes mandatory MPF contributions (note: catering/construction casual workers still owe from Day 1)."
            ),
            final_pay_exclusions=(
                "Payment in lieu of notice (代通知金) — EXCLUDED from Relevant Income",
                "Statutory Severance Payment (遣散費) under Cap. 57 — EXCLUDED from Relevant Income",
                "Statutory Long Service Payment (長期服務金) under Cap. 57 — EXCLUDED from Relevant Income",
            ),
            checklist=(
                "Confirm the employee was not already enrolled into eMPF voluntarily or under an earlier continuous contract.",
                "Retain start date and last employment date records for statutory audit proof.",
            ),
            official_sources=(URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
            statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
        )

    term_period = f"{termination_date.year:04d}-{termination_date.month:02d}"
    if scheme == "industry_scheme" and cat == "casual":
        reporting_req = False
        rep_deadline = None
        rep_note = "Under MPFA Industry Scheme rules, employers are not required to notify eMPF of a casual employee's termination."
    else:
        reporting_req = True
        rep_deadline, rep_note = next_contribution_due_date(term_period)

    # 1 May 2025 Abolition of MPF Offsetting Arrangement classification
    if termination_date < OFFSETTING_TRANSITION_DATE:
        off_status = "pre_transition_only"
        off_summary = (
            "Employment ended before 1 May 2025 (transition date): pre-abolition offsetting rules apply."
        )
    elif start_date >= OFFSETTING_TRANSITION_DATE:
        off_status = "post_transition_only_no_ermc_offset"
        off_summary = (
            "Employment commenced on or after 1 May 2025: employer mandatory contributions (ERMC) "
            "CANNOT be used to offset Severance Payment (SP) or Long Service Payment (LSP). "
            "Employer voluntary contributions (ERVC) and service-based gratuities may still be used."
        )
    else:
        off_status = "split_pre_and_post_transition"
        off_summary = (
            "Employment spans across 1 May 2025 (transition date): SP/LSP must be split into "
            "(1) pre-transition portion (service before 1 May 2025 — ERMC & ERVC CAN still offset) and "
            "(2) post-transition portion (service from 1 May 2025 onwards — ERMC CANNOT offset; ERVC & service-based gratuities can)."
        )

    exclusions = (
        "Payment in lieu of notice (代通知金) — EXCLUDED from Relevant Income",
        "Statutory Severance Payment (遣散費) under Cap. 57 — EXCLUDED from Relevant Income",
        "Statutory Long Service Payment (長期服務金) under Cap. 57 — EXCLUDED from Relevant Income",
    )

    checklist: List[str] = [
        f"Verify exact last date of employment ({termination_date.isoformat()}) and final Relevant Income (include final wages, accrued annual leave pay, commission/bonus; exclude items listed above).",
    ]
    if reporting_req and rep_deadline:
        checklist.append(
            f"Report termination (status T) and remit final contributions on portal.empf.org.hk on or before {rep_deadline}."
        )
    else:
        checklist.append("Ensure all daily/period Industry Scheme casual contributions up to last working day are remitted.")
    checklist.append(
        "If SP/LSP is payable, verify exact pre/post-transition figures using the Labour Department calculator (Cap. 57) or your accountant."
    )

    return TerminationEvaluation(
        supported=True,
        scheme_type=scheme,
        employee_category=cat,
        start_date=start_date,
        termination_date=termination_date,
        reporting_required_to_empf=reporting_req,
        reporting_deadline=rep_deadline,
        reporting_deadline_note=rep_note,
        offsetting_transition_status=off_status,
        offsetting_summary=off_summary,
        final_pay_exclusions=exclusions,
        checklist=tuple(checklist),
        official_sources=(URL_LABOUR_ABOLITION, URL_MPFA_OFFSETTING, URL_MPFA_EMPLOYER_FAQ, URL_CAP57),
        statutory_basis_as_of=STATUTORY_BASIS_AS_OF,
    )
