"""
Compensation business logic — salary breakdown calculation, assignment
management, effective-dating helpers.
"""
import logging
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet

from apps.common.audit import log_audit_event
from apps.employees.models import Employee
from apps.payroll.models import PayPeriod, PayPeriodStatus

from .models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)
from .validators import validate_no_overlapping_assignments

logger = logging.getLogger(__name__)

TWO_PLACES = Decimal("0.01")


# ---------------------------------------------------------------------------
# Salary breakdown / preview
# ---------------------------------------------------------------------------
def compute_salary_breakdown(
    structure: SalaryStructure,
    annual_ctc: Decimal,
) -> dict:
    """
    Given a structure and CTC, compute the per-component monthly & annual
    breakdown.  Returns a dict suitable for JSON response:

    {
      "annual_ctc": "1200000.00",
      "monthly_ctc": "100000.00",
      "components": [
        {
          "component_id": "<uuid>",
          "component_code": "BASIC",
          "component_name": "Basic Pay",
          "component_type": "earning",
          "calc_type": "pct_ctc",
          "calc_value": "40.0000",
          "annual_amount": "480000.00",
          "monthly_amount": "40000.00",
        },
        ...
      ],
      "totals": {
        "annual_earnings": "...",
        "annual_deductions": "...",
        "annual_employer_contributions": "...",
        "monthly_earnings": "...",
        "monthly_deductions": "...",
        "monthly_net": "...",
      }
    }
    """
    lines = (
        SalaryStructureLine.objects.filter(structure=structure)
        .select_related("component")
        .order_by("sort_order")
    )

    components = []
    basic_annual = Decimal("0")

    # First pass: resolve basic (needed for pct_basic lines)
    for line in lines:
        if line.component.category == SalaryComponent.Category.BASIC:
            basic_annual = _calc_annual(line, annual_ctc, Decimal("0"))
            break

    # Second pass: compute all
    totals = {
        "annual_earnings": Decimal("0"),
        "annual_deductions": Decimal("0"),
        "annual_employer_contributions": Decimal("0"),
    }

    for line in lines:
        annual_amount = _calc_annual(line, annual_ctc, basic_annual)
        monthly_amount = (annual_amount / 12).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

        components.append({
            "component_id": str(line.component.pk),
            "component_code": line.component.code,
            "component_name": line.component.name,
            "component_type": line.component.component_type,
            "category": line.component.category,
            "taxability": line.component.taxability,
            "calc_type": line.calc_type,
            "calc_value": str(line.value),
            "annual_amount": str(annual_amount),
            "monthly_amount": str(monthly_amount),
        })

        if line.component.component_type == SalaryComponent.ComponentType.EARNING:
            totals["annual_earnings"] += annual_amount
        elif line.component.component_type == SalaryComponent.ComponentType.DEDUCTION:
            totals["annual_deductions"] += annual_amount
        elif line.component.component_type == SalaryComponent.ComponentType.EMPLOYER_CONTRIBUTION:
            totals["annual_employer_contributions"] += annual_amount

    monthly_earnings = (totals["annual_earnings"] / 12).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    monthly_deductions = (totals["annual_deductions"] / 12).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    return {
        "annual_ctc": str(annual_ctc.quantize(TWO_PLACES)),
        "monthly_ctc": str((annual_ctc / 12).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)),
        "components": components,
        "totals": {
            "annual_earnings": str(totals["annual_earnings"].quantize(TWO_PLACES)),
            "annual_deductions": str(totals["annual_deductions"].quantize(TWO_PLACES)),
            "annual_employer_contributions": str(totals["annual_employer_contributions"].quantize(TWO_PLACES)),
            "monthly_earnings": str(monthly_earnings),
            "monthly_deductions": str(monthly_deductions),
            "monthly_net": str((monthly_earnings - monthly_deductions).quantize(TWO_PLACES)),
        },
    }


def _calc_annual(
    line: SalaryStructureLine,
    annual_ctc: Decimal,
    basic_annual: Decimal,
) -> Decimal:
    """Compute the annual amount for a single structure line."""
    if line.calc_type == SalaryStructureLine.CalcType.FLAT:
        return line.value.quantize(TWO_PLACES)
    elif line.calc_type == SalaryStructureLine.CalcType.PCT_OF_CTC:
        return (annual_ctc * line.value / 100).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    elif line.calc_type == SalaryStructureLine.CalcType.PCT_OF_BASIC:
        return (basic_annual * line.value / 100).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    else:
        raise ValueError(f"Unsupported calc_type: {line.calc_type}")


# ---------------------------------------------------------------------------
# Assignment management
# ---------------------------------------------------------------------------
def get_current_assignment(employee: Employee, as_of: Optional[date] = None) -> Optional[EmployeeSalaryAssignment]:
    """Return the effective salary assignment for an employee on a given date.
    
    When as_of is provided, uses date-range matching (ignores is_active flag)
    to correctly handle historical lookups of superseded assignments.
    When as_of is None (today), filters by is_active=True for efficiency.
    """
    target_date = as_of or date.today()
    qs = EmployeeSalaryAssignment.objects.filter(
        employee=employee,
        effective_from__lte=target_date,
    ).filter(Q(effective_to__isnull=True) | Q(effective_to__gte=target_date))

    if as_of is None:
        # For "current" lookups, only active assignments matter
        qs = qs.filter(is_active=True)

    return (
        qs.order_by("-effective_from")
        .select_related("structure")
        .first()
    )


def get_assignment_history(employee: Employee) -> QuerySet[EmployeeSalaryAssignment]:
    """Full chronological assignment history for an employee."""
    return (
        EmployeeSalaryAssignment.objects.filter(employee=employee)
        .select_related("structure", "approved_by")
        .order_by("-effective_from")
    )


@transaction.atomic
def assign_salary_structure(
    *,
    employee: Employee,
    structure: SalaryStructure,
    annual_ctc: Decimal,
    effective_from: date,
    effective_to: Optional[date] = None,
    reason: str = "",
    approved_by=None,
    actor=None,
    request=None,
) -> EmployeeSalaryAssignment:
    """
    Assign a salary structure to an employee with effective dating.
    Auto-closes any previous open-ended assignment.
    Validates no hard overlaps exist.
    """
    # ---- Period-gate: block writes if the covering pay period is locked/closed ----
    covering_period = (
        PayPeriod.objects.filter(
            company=employee.company,
            period_start__lte=effective_from,
            period_end__gte=effective_from,
        )
        .exclude(status=PayPeriodStatus.OPEN)
        .first()
    )
    if covering_period is not None:
        raise ValidationError(
            f"Cannot assign salary: the covering pay period "
            f"({covering_period}) is '{covering_period.get_status_display()}'. "
            f"Only OPEN periods allow data changes."
        )

    # Validate no overlapping assignments (catch true overlaps before auto-close)
    validate_no_overlapping_assignments(
        employee=employee,
        effective_from=effective_from,
        effective_to=effective_to,
    )

    # Auto-close previous open-ended assignments
    prev_open = EmployeeSalaryAssignment.objects.filter(
        employee=employee,
        is_active=True,
        effective_to__isnull=True,
    )
    for prev in prev_open:
        if prev.effective_from < effective_from:
            prev.effective_to = effective_from
            prev.is_active = False
            prev.save(update_fields=["effective_to", "is_active", "updated_at"])

    assignment = EmployeeSalaryAssignment.objects.create(
        employee=employee,
        structure=structure,
        annual_ctc=annual_ctc,
        effective_from=effective_from,
        effective_to=effective_to,
        reason=reason,
        approved_by=approved_by,
        is_active=True,
    )

    log_audit_event(
        action="salary.assigned",
        category="data",
        actor=actor,
        target_type="Employee",
        target_id=employee.pk,
        company=employee.company,
        request=request,
        metadata={
            "employee_id": employee.employee_id,
            "structure_code": structure.code,
            "annual_ctc": str(annual_ctc),
            "effective_from": str(effective_from),
        },
    )

    return assignment


@transaction.atomic
def close_salary_assignment(
    *,
    assignment: EmployeeSalaryAssignment,
    effective_to: date,
    actor=None,
    request=None,
) -> EmployeeSalaryAssignment:
    """Explicitly close/deactivate a salary assignment."""
    assignment.effective_to = effective_to
    assignment.is_active = False
    assignment.save(update_fields=["effective_to", "is_active", "updated_at"])

    log_audit_event(
        action="salary.assignment_closed",
        category="data",
        actor=actor,
        target_type="Employee",
        target_id=assignment.employee_id,
        company=assignment.employee.company,
        request=request,
        metadata={
            "assignment_id": str(assignment.pk),
            "structure_code": assignment.structure.code,
            "effective_to": str(effective_to),
        },
    )
    return assignment
