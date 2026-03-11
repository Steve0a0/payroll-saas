"""
Service layer for Payroll Calendar & Pay Periods.

Responsibilities:
  - Generate 12 monthly pay periods for a given financial year.
  - Status transitions: lock / unlock / close.
  - Audit every mutation.
"""
import calendar
from datetime import date

from django.db import transaction
from django.utils import timezone as tz

from apps.common.audit import log_audit_event

from .models import PayPeriod, PayPeriodStatus, PayrollCalendar


# ====================================================================
#  FY period generation
# ====================================================================


def _fy_months(country_code: str):
    """
    Return ordered list of (month_number, year_offset) for a financial year.
    India (IN): Apr (0) … Mar (+1).  Default: Jan (0) … Dec (0).
    year_offset is added to fy_start_year to get the calendar year.
    """
    if country_code.upper() == "IN":
        # Apr=4..Dec=12 in start year, Jan=1..Mar=3 in next year
        return [(m, 0) for m in range(4, 13)] + [(m, 1) for m in range(1, 4)]
    # Calendar-year FY (generic fallback)
    return [(m, 0) for m in range(1, 13)]


def _fy_label(country_code: str, fy_start_year: int) -> str:
    """Human-friendly FY label, e.g. '2025-2026' for India."""
    if country_code.upper() == "IN":
        return f"{fy_start_year}-{fy_start_year + 1}"
    return str(fy_start_year)


def generate_periods(
    cal: PayrollCalendar,
    fy_start_year: int,
    *,
    request=None,
    actor=None,
) -> list[PayPeriod]:
    """
    Generate 12 monthly PayPeriod rows for *cal* in *fy_start_year*.

    Raises ValueError if periods already exist for that FY.
    Returns the list of created PayPeriod objects.
    """
    existing = PayPeriod.objects.filter(
        calendar=cal,
        fy_start_year=fy_start_year,
    ).exists()
    if existing:
        fy_label = _fy_label(cal.country_code, fy_start_year)
        raise ValueError(
            f"Periods for FY {fy_label} already exist on calendar '{cal.code}'."
        )

    fy_label = _fy_label(cal.country_code, fy_start_year)
    months = _fy_months(cal.country_code)
    periods: list[PayPeriod] = []

    with transaction.atomic():
        for month_num, year_offset in months:
            year = fy_start_year + year_offset
            _, last_day = calendar.monthrange(year, month_num)
            start = date(year, month_num, 1)
            end = date(year, month_num, last_day)
            cal_days = (end - start).days + 1

            periods.append(
                PayPeriod(
                    company=cal.company,
                    calendar=cal,
                    financial_year_label=fy_label,
                    fy_start_year=fy_start_year,
                    month=month_num,
                    period_start=start,
                    period_end=end,
                    calendar_days=cal_days,
                    status=PayPeriodStatus.OPEN,
                )
            )

        PayPeriod.objects.bulk_create(periods)

    # Audit
    log_audit_event(
        action=f"generated_fy_periods:{fy_label}",
        category="data",
        actor=actor,
        target_type="PayrollCalendar",
        target_id=str(cal.pk),
        company=cal.company,
        request=request,
        metadata={
            "calendar_code": cal.code,
            "fy_start_year": fy_start_year,
            "fy_label": fy_label,
            "period_count": len(periods),
        },
    )

    return periods


# ====================================================================
#  Status transitions
# ====================================================================


class TransitionError(Exception):
    """Raised when a status transition is not allowed."""
    pass


def lock_period(
    period: PayPeriod,
    *,
    actor=None,
    request=None,
    notes: str = "",
) -> PayPeriod:
    """OPEN → LOCKED.  Raises TransitionError if not OPEN."""
    if period.status != PayPeriodStatus.OPEN:
        raise TransitionError(
            f"Cannot lock period {period}: current status is '{period.get_status_display()}'."
        )
    period.status = PayPeriodStatus.LOCKED
    period.locked_at = tz.now()
    period.locked_by = actor
    if notes:
        period.notes = notes
    period.save(update_fields=["status", "locked_at", "locked_by", "notes", "updated_at"])

    log_audit_event(
        action="period_locked",
        category="data",
        actor=actor,
        target_type="PayPeriod",
        target_id=str(period.pk),
        company=period.company,
        request=request,
        metadata={
            "calendar_code": period.calendar.code,
            "fy_label": period.financial_year_label,
            "month": period.month,
        },
    )
    return period


def unlock_period(
    period: PayPeriod,
    *,
    actor=None,
    request=None,
    notes: str = "",
) -> PayPeriod:
    """LOCKED → OPEN.  Raises TransitionError if not LOCKED."""
    if period.status != PayPeriodStatus.LOCKED:
        raise TransitionError(
            f"Cannot unlock period {period}: current status is '{period.get_status_display()}'."
        )
    period.status = PayPeriodStatus.OPEN
    period.locked_at = None
    period.locked_by = None
    if notes:
        period.notes = notes
    period.save(update_fields=["status", "locked_at", "locked_by", "notes", "updated_at"])

    log_audit_event(
        action="period_unlocked",
        category="data",
        actor=actor,
        target_type="PayPeriod",
        target_id=str(period.pk),
        company=period.company,
        request=request,
        metadata={
            "calendar_code": period.calendar.code,
            "fy_label": period.financial_year_label,
            "month": period.month,
        },
    )
    return period


def close_period(
    period: PayPeriod,
    *,
    actor=None,
    request=None,
    notes: str = "",
) -> PayPeriod:
    """LOCKED → CLOSED.  Raises TransitionError if not LOCKED."""
    if period.status != PayPeriodStatus.LOCKED:
        raise TransitionError(
            f"Cannot close period {period}: must be LOCKED first "
            f"(current status is '{period.get_status_display()}')."
        )
    period.status = PayPeriodStatus.CLOSED
    period.closed_at = tz.now()
    period.closed_by = actor
    if notes:
        period.notes = notes
    period.save(update_fields=["status", "closed_at", "closed_by", "notes", "updated_at"])

    log_audit_event(
        action="period_closed",
        category="data",
        actor=actor,
        target_type="PayPeriod",
        target_id=str(period.pk),
        company=period.company,
        request=request,
        metadata={
            "calendar_code": period.calendar.code,
            "fy_label": period.financial_year_label,
            "month": period.month,
        },
    )
    return period


# ====================================================================
#  Helpers
# ====================================================================


def get_available_fy_years(cal: PayrollCalendar, look_ahead: int = 2) -> list[int]:
    """
    Return FY start years that have NOT yet been generated for *cal*.
    Offers the current FY and *look_ahead* future FYs.
    """
    today = tz.localdate()
    if cal.country_code.upper() == "IN":
        current_fy = today.year if today.month >= 4 else today.year - 1
    else:
        current_fy = today.year

    candidates = list(range(current_fy, current_fy + look_ahead + 1))
    existing = set(
        PayPeriod.objects.filter(
            calendar=cal,
            fy_start_year__in=candidates,
        ).values_list("fy_start_year", flat=True).distinct()
    )
    return [y for y in candidates if y not in existing]


def get_generated_fy_years(cal: PayrollCalendar) -> list[int]:
    """Return sorted list of FY start years already generated for *cal*."""
    return list(
        PayPeriod.objects.filter(calendar=cal)
        .values_list("fy_start_year", flat=True)
        .distinct()
        .order_by("fy_start_year")
    )
