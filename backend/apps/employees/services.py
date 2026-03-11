"""
Business logic / service layer for the employees app.
"""
import logging
from datetime import date as date_type
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q, QuerySet

from apps.common.audit import log_audit_event
from apps.companies.models import Company

from .models import Department, Designation, Employee, Grade, Location

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

def get_employees_for_company(
    company: Company,
    *,
    status: Optional[str] = None,
    department_id: Optional[str] = None,
    search: Optional[str] = None,
) -> QuerySet[Employee]:
    """Return filtered employee queryset for a company."""
    qs = Employee.objects.filter(company=company).select_related(
        "department", "designation", "grade", "location", "reporting_manager",
    )
    if status:
        qs = qs.filter(status=status)
    if department_id:
        qs = qs.filter(department_id=department_id)
    if search:
        qs = qs.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(employee_id__icontains=search)
            | Q(work_email__icontains=search)
        )
    return qs


def get_departments_for_company(company: Company) -> QuerySet[Department]:
    """Return departments with employee count annotations."""
    return (
        Department.objects.filter(company=company)
        .annotate(employee_count=Count("employees"))
    )


def get_org_chart(company: Company) -> list[dict]:
    """Build a flat list representing the org hierarchy."""
    employees = (
        Employee.objects.filter(company=company, status__in=["active", "on_leave", "on_notice"])
        .select_related("department", "designation")
        .values(
            "id", "employee_id", "first_name", "last_name",
            "designation__name", "department__name",
            "reporting_manager_id",
        )
    )
    return list(employees)


# ---------------------------------------------------------------------------
# Create / Update / Exit
# ---------------------------------------------------------------------------

@transaction.atomic
def create_employee(
    *,
    company: Company,
    data: dict,
    actor=None,
    request=None,
) -> Employee:
    """Create an employee record + audit log."""
    employee = Employee.objects.create(company=company, **data)
    log_audit_event(
        action="employee.created",
        category="data",
        actor=actor,
        target_type="Employee",
        target_id=employee.pk,
        company=company,
        request=request,
        metadata={"employee_id": employee.employee_id, "name": employee.full_name},
    )
    return employee


@transaction.atomic
def update_employee(
    *,
    employee: Employee,
    data: dict,
    actor=None,
    request=None,
) -> Employee:
    """Update employee fields with audit trail."""
    changed_fields = {}
    for attr, value in data.items():
        old_val = getattr(employee, attr, None)
        if old_val != value:
            changed_fields[attr] = {"old": str(old_val), "new": str(value)}
            setattr(employee, attr, value)

    if changed_fields:
        employee.save()
        log_audit_event(
            action="employee.updated",
            category="data",
            actor=actor,
            target_type="Employee",
            target_id=employee.pk,
            company=employee.company,
            request=request,
            metadata={
                "employee_id": employee.employee_id,
                "changed_fields": changed_fields,
            },
        )
    return employee


@transaction.atomic
def update_employee_status(
    *,
    employee: Employee,
    new_status: str,
    actor=None,
    request=None,
) -> Employee:
    """Change employee status with audit trail."""
    old_status = employee.status
    employee.status = new_status
    employee.save(update_fields=["status", "updated_at"])

    log_audit_event(
        action="employee.status_changed",
        category="data",
        actor=actor,
        target_type="Employee",
        target_id=employee.pk,
        company=employee.company,
        request=request,
        metadata={
            "employee_id": employee.employee_id,
            "old_status": old_status,
            "new_status": new_status,
        },
    )
    return employee


@transaction.atomic
def exit_employee(
    *,
    employee: Employee,
    date_of_exit: date_type,
    reason: str = "",
    actor=None,
    request=None,
) -> Employee:
    """
    Full employee exit flow:
    1. Validate business rules (date_of_exit >= date_of_joining)
    2. Set date_of_exit + status → terminated
    3. Close any open salary assignments
    4. Audit log
    """
    from apps.compensation.models import EmployeeSalaryAssignment

    if employee.status in (Employee.Status.TERMINATED, Employee.Status.RETIRED):
        raise ValidationError("Employee is already exited.")

    if employee.date_of_joining and date_of_exit < employee.date_of_joining:
        raise ValidationError("Exit date cannot be before joining date.")

    old_status = employee.status
    employee.date_of_exit = date_of_exit
    employee.status = Employee.Status.TERMINATED
    employee.save(update_fields=["date_of_exit", "status", "updated_at"])

    # Close open salary assignments
    open_assignments = EmployeeSalaryAssignment.objects.filter(
        employee=employee,
        is_active=True,
        effective_to__isnull=True,
    )
    closed_count = 0
    for assignment in open_assignments:
        assignment.effective_to = date_of_exit
        assignment.save(update_fields=["effective_to", "updated_at"])
        closed_count += 1

    log_audit_event(
        action="employee.exited",
        category="data",
        actor=actor,
        target_type="Employee",
        target_id=employee.pk,
        company=employee.company,
        request=request,
        metadata={
            "employee_id": employee.employee_id,
            "old_status": old_status,
            "date_of_exit": str(date_of_exit),
            "reason": reason,
            "assignments_closed": closed_count,
        },
    )
    return employee
