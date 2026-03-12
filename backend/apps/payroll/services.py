"""
Service layer for Payroll Calendar, Pay Periods, Attendance & Variable Inputs.

Responsibilities:
  - Generate 12 monthly pay periods for a given financial year.
  - Status transitions: lock / unlock / close.
  - CRUD for AttendanceInput and VariableInput (with period-open guard).
  - Bulk upsert for attendance and variable inputs.
  - Audit every mutation.
"""
import calendar
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone as tz

from apps.common.audit import log_audit_event

from .models import (
    AttendanceInput,
    InputSource,
    PayPeriod,
    PayPeriodStatus,
    PayrollCalendar,
    VariableInput,
)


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


# ====================================================================
#  Period editability guard
# ====================================================================


class PeriodNotEditableError(Exception):
    """Raised when attempting to mutate data in a non-OPEN period."""
    pass


def assert_period_open(period: PayPeriod) -> None:
    """Raise if period is not OPEN."""
    if period.status != PayPeriodStatus.OPEN:
        raise PeriodNotEditableError(
            f"Pay period '{period}' is {period.get_status_display()}. "
            f"Only OPEN periods accept input changes."
        )


# ====================================================================
#  Attendance Input services
# ====================================================================


def create_attendance_input(
    *,
    company,
    pay_period: PayPeriod,
    employee,
    paid_days: Decimal = Decimal("0"),
    lop_days: Decimal = Decimal("0"),
    overtime_hours: Decimal = Decimal("0"),
    shift_allowance_amount: Decimal = Decimal("0"),
    source: str = InputSource.MANUAL,
    uploaded_batch=None,
    remarks: str = "",
    actor=None,
    request=None,
) -> AttendanceInput:
    """Create a single attendance input row. Enforces period-open guard."""
    assert_period_open(pay_period)
    obj = AttendanceInput.objects.create(
        company=company,
        pay_period=pay_period,
        employee=employee,
        paid_days=paid_days,
        lop_days=lop_days,
        overtime_hours=overtime_hours,
        shift_allowance_amount=shift_allowance_amount,
        source=source,
        uploaded_batch=uploaded_batch,
        remarks=remarks,
        created_by=actor,
        updated_by=actor,
    )
    log_audit_event(
        action="attendance_input_created",
        category="data",
        actor=actor,
        target_type="AttendanceInput",
        target_id=str(obj.pk),
        company=company,
        request=request,
        metadata={
            "employee_id": str(employee.pk),
            "pay_period_id": str(pay_period.pk),
            "source": source,
        },
    )
    return obj


def update_attendance_input(
    instance: AttendanceInput,
    *,
    data: dict,
    actor=None,
    request=None,
) -> AttendanceInput:
    """Update an existing attendance input row."""
    assert_period_open(instance.pay_period)
    before = {
        "paid_days": str(instance.paid_days),
        "lop_days": str(instance.lop_days),
        "overtime_hours": str(instance.overtime_hours),
        "shift_allowance_amount": str(instance.shift_allowance_amount),
    }
    for field in (
        "paid_days", "lop_days", "overtime_hours",
        "shift_allowance_amount", "remarks",
    ):
        if field in data:
            setattr(instance, field, data[field])
    instance.updated_by = actor
    instance.save()
    log_audit_event(
        action="attendance_input_updated",
        category="data",
        actor=actor,
        target_type="AttendanceInput",
        target_id=str(instance.pk),
        company=instance.company,
        request=request,
        metadata={
            "employee_id": str(instance.employee_id),
            "before": before,
        },
    )
    return instance


def delete_attendance_input(
    instance: AttendanceInput,
    *,
    actor=None,
    request=None,
) -> None:
    """Delete an attendance input row. Period must be OPEN."""
    assert_period_open(instance.pay_period)
    meta = {
        "employee_id": str(instance.employee_id),
        "pay_period_id": str(instance.pay_period_id),
    }
    company = instance.company
    pk = str(instance.pk)
    instance.delete()
    log_audit_event(
        action="attendance_input_deleted",
        category="data",
        actor=actor,
        target_type="AttendanceInput",
        target_id=pk,
        company=company,
        request=request,
        metadata=meta,
    )


def bulk_upsert_attendance(
    *,
    company,
    pay_period: PayPeriod,
    rows: list[dict],
    source: str = InputSource.MANUAL,
    uploaded_batch=None,
    actor=None,
    request=None,
) -> dict:
    """
    Upsert attendance rows by (company, pay_period, employee).
    Returns {"created": int, "updated": int}.
    """
    assert_period_open(pay_period)
    from apps.employees.models import Employee

    emp_map = {
        e.employee_id: e
        for e in Employee.objects.filter(company=company)
    }
    created = 0
    updated = 0
    with transaction.atomic():
        for row in rows:
            emp_code = str(row["employee_id"]).strip()
            emp = emp_map.get(emp_code)
            if not emp:
                continue  # skip unknown employees
            defaults = {
                "paid_days": Decimal(str(row.get("paid_days", 0))),
                "lop_days": Decimal(str(row.get("lop_days", 0))),
                "overtime_hours": Decimal(
                    str(row.get("overtime_hours", 0))
                ),
                "shift_allowance_amount": Decimal(
                    str(row.get("shift_allowance_amount", 0))
                ),
                "source": source,
                "uploaded_batch": uploaded_batch,
                "updated_by": actor,
                "remarks": str(row.get("remarks", "")),
            }
            _, is_new = AttendanceInput.objects.update_or_create(
                company=company,
                pay_period=pay_period,
                employee=emp,
                defaults=defaults,
            )
            if is_new:
                created += 1
            else:
                updated += 1

    log_audit_event(
        action="attendance_bulk_upsert",
        category="data",
        actor=actor,
        target_type="PayPeriod",
        target_id=str(pay_period.pk),
        company=company,
        request=request,
        metadata={
            "source": source,
            "created": created,
            "updated": updated,
            "total_rows": len(rows),
        },
    )
    return {"created": created, "updated": updated}


# ====================================================================
#  Variable Input services
# ====================================================================


def create_variable_input(
    *,
    company,
    pay_period: PayPeriod,
    employee,
    component,
    amount: Decimal,
    input_type: str = "",
    description: str = "",
    source: str = InputSource.MANUAL,
    uploaded_batch=None,
    actor=None,
    request=None,
) -> VariableInput:
    """Create a single variable input row."""
    assert_period_open(pay_period)
    obj = VariableInput.objects.create(
        company=company,
        pay_period=pay_period,
        employee=employee,
        component=component,
        amount=amount,
        input_type=input_type,
        description=description,
        source=source,
        uploaded_batch=uploaded_batch,
        created_by=actor,
        updated_by=actor,
    )
    log_audit_event(
        action="variable_input_created",
        category="data",
        actor=actor,
        target_type="VariableInput",
        target_id=str(obj.pk),
        company=company,
        request=request,
        metadata={
            "employee_id": str(employee.pk),
            "component_id": str(component.pk),
            "amount": str(amount),
            "source": source,
        },
    )
    return obj


def update_variable_input(
    instance: VariableInput,
    *,
    data: dict,
    actor=None,
    request=None,
) -> VariableInput:
    """Update an existing variable input row."""
    assert_period_open(instance.pay_period)
    before = {"amount": str(instance.amount)}
    for field in ("amount", "description", "input_type"):
        if field in data:
            setattr(instance, field, data[field])
    instance.updated_by = actor
    instance.save()
    log_audit_event(
        action="variable_input_updated",
        category="data",
        actor=actor,
        target_type="VariableInput",
        target_id=str(instance.pk),
        company=instance.company,
        request=request,
        metadata={
            "employee_id": str(instance.employee_id),
            "component_id": str(instance.component_id),
            "before": before,
        },
    )
    return instance


def delete_variable_input(
    instance: VariableInput,
    *,
    actor=None,
    request=None,
) -> None:
    """Delete a variable input row. Period must be OPEN."""
    assert_period_open(instance.pay_period)
    meta = {
        "employee_id": str(instance.employee_id),
        "component_id": str(instance.component_id),
        "pay_period_id": str(instance.pay_period_id),
    }
    company = instance.company
    pk = str(instance.pk)
    instance.delete()
    log_audit_event(
        action="variable_input_deleted",
        category="data",
        actor=actor,
        target_type="VariableInput",
        target_id=pk,
        company=company,
        request=request,
        metadata=meta,
    )


def bulk_upsert_variable_inputs(
    *,
    company,
    pay_period: PayPeriod,
    rows: list[dict],
    source: str = InputSource.MANUAL,
    uploaded_batch=None,
    actor=None,
    request=None,
) -> dict:
    """
    Upsert variable input rows by
    (company, pay_period, employee, component).
    Returns {"created": int, "updated": int}.
    """
    assert_period_open(pay_period)
    from apps.compensation.models import SalaryComponent
    from apps.employees.models import Employee

    emp_map = {
        e.employee_id: e
        for e in Employee.objects.filter(company=company)
    }
    comp_map = {
        c.code: c
        for c in SalaryComponent.objects.filter(
            company=company, is_active=True,
        )
    }
    created = 0
    updated = 0
    with transaction.atomic():
        for row in rows:
            emp_code = str(row["employee_id"]).strip()
            comp_code = str(row["component_code"]).strip()
            emp = emp_map.get(emp_code)
            comp = comp_map.get(comp_code)
            if not emp or not comp:
                continue
            defaults = {
                "amount": Decimal(str(row["amount"])),
                "description": str(row.get("description", "")),
                "source": source,
                "uploaded_batch": uploaded_batch,
                "updated_by": actor,
            }
            _, is_new = VariableInput.objects.update_or_create(
                company=company,
                pay_period=pay_period,
                employee=emp,
                component=comp,
                defaults=defaults,
            )
            if is_new:
                created += 1
            else:
                updated += 1

    log_audit_event(
        action="variable_input_bulk_upsert",
        category="data",
        actor=actor,
        target_type="PayPeriod",
        target_id=str(pay_period.pk),
        company=company,
        request=request,
        metadata={
            "source": source,
            "created": created,
            "updated": updated,
            "total_rows": len(rows),
        },
    )
    return {"created": created, "updated": updated}
