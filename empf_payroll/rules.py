"""Deterministic Hong Kong MPF statutory calculation rules (monthly-paid regular staff).

All monetary calculations use exact Decimal arithmetic with ROUND_HALF_UP.
Rules reflect Hong Kong MPFA statutory thresholds ($7,100 min / $30,000 max / 5% / $1,500 cap),
the 10th-of-next-month statutory contribution day, and the 30-day new-hire employee
contribution holiday rule for calendar-month wage periods.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional, Tuple

from .models import ContributionResult, HolidayEvaluation

MIN_RELEVANT_INCOME = Decimal("7100.00")
MAX_RELEVANT_INCOME = Decimal("30000.00")
STATUTORY_RATE = Decimal("0.05")
MAX_MANDATORY_CONTRIBUTION = Decimal("1500.00")

VALID_STATUSES = frozenset({"N", "E", "T"})
PERIOD_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def round_hkd(amount: Decimal) -> Decimal:
    """Round a Decimal amount half-up to 2 decimal places (HKD cents)."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


_CURRENCY_PREFIX_RE = re.compile(r"^(?:hkd|hk\$|\$)\s*", re.IGNORECASE)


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


def next_contribution_due_date(period: str) -> Tuple[str, Optional[str]]:
    """Return (YYYY-MM-10 due date, optional weekend advisory note).

    Under MPFA rules, if the 10th falls on a Saturday, Sunday, or public holiday,
    the contribution day is extended to the next working day. Public holidays are
    not hardcoded; weekend occurrences are flagged deterministically.
    """
    year, month = parse_period(period)
    due_year, due_month = (year + 1, 1) if month == 12 else (year, month + 1)
    due = date(due_year, due_month, 10)
    weekday = due.weekday()  # 5 = Saturday, 6 = Sunday
    if weekday == 5:
        shifted = due + timedelta(days=2)
        return (
            due.isoformat(),
            f"{due.isoformat()} is a Saturday; statutory due date shifts to at least {shifted.isoformat()} (verify HK public holidays).",
        )
    if weekday == 6:
        shifted = due + timedelta(days=1)
        return (
            due.isoformat(),
            f"{due.isoformat()} is a Sunday; statutory due date shifts to at least {shifted.isoformat()} (verify HK public holidays).",
        )
    return due.isoformat(), None


def evaluate_new_hire_holiday(
    start_date: date,
    period: Optional[str] = None,
) -> HolidayEvaluation:
    """Evaluate the 30-day employee mandatory contribution holiday for calendar-month wage cycles.

    Under Hong Kong MPF rules for regular monthly-paid employees (1st to end of month):
      - Employer mandatory contributions start from Day 1 of employment.
      - Employee is exempt for the first 30 calendar days (`start_date` through
        `start_date + 29 days`) AND any incomplete wage period immediately following
        the 30th day.
      - Consequently, for standard calendar-month wage cycles, employee mandatory
        contributions commence on the first full calendar month strictly after `day_30`.
    """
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
        f"Monthly statutory thresholds: min HK${MIN_RELEVANT_INCOME}, "
        f"max HK${MAX_RELEVANT_INCOME}, cap HK${MAX_MANDATORY_CONTRIBUTION}."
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
        holiday=holiday_eval,
        notes=tuple(notes),
    )
