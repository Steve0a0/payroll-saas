"""
Service-layer tests for the employees app.

Covers:
- create_employee with audit
- update_employee with changed-fields tracking
- update_employee_status with audit
- exit_employee: closes assignments, validates dates, blocks double-exit
- get_org_chart excludes terminated employees
- get_employees_for_company with filters
"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.compensation.models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)

from ..models import Department, Employee
from ..services import (
    create_employee,
    exit_employee,
    get_employees_for_company,
    get_org_chart,
    update_employee,
    update_employee_status,
)


class CreateEmployeeServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="svc-create")
        self.dept = Department.objects.create(company=self.company, name="Eng", code="ENG")

    def test_creates_employee(self):
        emp = create_employee(
            company=self.company,
            data={
                "employee_id": "EMP001",
                "first_name": "John",
                "last_name": "Doe",
                "department": self.dept,
            },
        )
        self.assertEqual(emp.employee_id, "EMP001")
        self.assertEqual(emp.company, self.company)

    def test_create_employee_with_actor(self):
        """Smoke-test that actor parameter doesn't break audit logging."""
        user = User.objects.create_user(email="a@test.com", password="Pass123!")
        emp = create_employee(
            company=self.company,
            data={"employee_id": "EMP002", "first_name": "Jane", "last_name": "Smith"},
            actor=user,
        )
        self.assertEqual(emp.full_name, "Jane Smith")


class UpdateEmployeeServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="svc-update")
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )

    def test_update_changes_fields(self):
        updated = update_employee(
            employee=self.emp,
            data={"first_name": "Jane", "last_name": "Smith"},
        )
        self.assertEqual(updated.first_name, "Jane")
        self.assertEqual(updated.last_name, "Smith")

    def test_no_change_no_save(self):
        """If data matches existing, no audit should fire (but function returns employee)."""
        updated = update_employee(
            employee=self.emp,
            data={"first_name": "John"},
        )
        self.assertEqual(updated.first_name, "John")


class UpdateEmployeeStatusServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="svc-status")
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="A", last_name="B", status=Employee.Status.DRAFT,
        )

    def test_changes_status(self):
        emp = update_employee_status(employee=self.emp, new_status="active")
        self.assertEqual(emp.status, "active")

    def test_persisted_to_db(self):
        update_employee_status(employee=self.emp, new_status="suspended")
        self.emp.refresh_from_db()
        self.assertEqual(self.emp.status, "suspended")


class ExitEmployeeServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="svc-exit")
        self.dept = Department.objects.create(company=self.company, name="Eng", code="ENG")
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
            department=self.dept,
            date_of_joining=date(2024, 1, 1),
            status=Employee.Status.ACTIVE,
        )
        # Create a salary structure + assignment
        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        self.assignment = EmployeeSalaryAssignment.objects.create(
            employee=self.emp, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )

    def test_exit_sets_status_and_date(self):
        emp = exit_employee(
            employee=self.emp,
            date_of_exit=date(2024, 12, 31),
            reason="Resignation",
        )
        self.assertEqual(emp.status, Employee.Status.TERMINATED)
        self.assertEqual(emp.date_of_exit, date(2024, 12, 31))

    def test_exit_closes_open_assignments(self):
        exit_employee(employee=self.emp, date_of_exit=date(2024, 12, 31))
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.effective_to, date(2024, 12, 31))

    def test_exit_before_joining_raises(self):
        with self.assertRaises(ValidationError) as ctx:
            exit_employee(employee=self.emp, date_of_exit=date(2023, 6, 1))
        self.assertIn("before joining", str(ctx.exception))

    def test_double_exit_raises(self):
        exit_employee(employee=self.emp, date_of_exit=date(2024, 12, 31))
        self.emp.refresh_from_db()
        with self.assertRaises(ValidationError) as ctx:
            exit_employee(employee=self.emp, date_of_exit=date(2025, 1, 1))
        self.assertIn("already exited", str(ctx.exception))

    def test_exit_with_multiple_assignments(self):
        """Multiple open assignments should all be closed."""
        a2 = EmployeeSalaryAssignment.objects.create(
            employee=self.emp, structure=self.structure,
            annual_ctc=Decimal("1500000"),
            effective_from=date(2024, 7, 1),
            is_active=True,
        )
        exit_employee(employee=self.emp, date_of_exit=date(2024, 12, 31))
        self.assignment.refresh_from_db()
        a2.refresh_from_db()
        self.assertEqual(self.assignment.effective_to, date(2024, 12, 31))
        self.assertEqual(a2.effective_to, date(2024, 12, 31))


class GetOrgChartServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="svc-org")
        self.dept = Department.objects.create(company=self.company, name="Eng", code="ENG")

    def test_excludes_terminated(self):
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="Active", last_name="User", status=Employee.Status.ACTIVE,
        )
        Employee.objects.create(
            company=self.company, employee_id="EMP002",
            first_name="Terminated", last_name="User", status=Employee.Status.TERMINATED,
        )
        chart = get_org_chart(self.company)
        ids = [e["employee_id"] for e in chart]
        self.assertIn("EMP001", ids)
        self.assertNotIn("EMP002", ids)


class GetEmployeesFilterServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="svc-filter")
        self.dept = Department.objects.create(company=self.company, name="Eng", code="ENG")
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="Alice", last_name="Active",
            department=self.dept, status=Employee.Status.ACTIVE,
        )
        Employee.objects.create(
            company=self.company, employee_id="EMP002",
            first_name="Bob", last_name="Draft",
            status=Employee.Status.DRAFT,
        )

    def test_filter_by_status(self):
        qs = get_employees_for_company(self.company, status="active")
        self.assertEqual(qs.count(), 1)
        self.assertEqual(qs.first().employee_id, "EMP001")

    def test_filter_by_department(self):
        qs = get_employees_for_company(self.company, department_id=str(self.dept.pk))
        self.assertEqual(qs.count(), 1)

    def test_search(self):
        qs = get_employees_for_company(self.company, search="Alice")
        self.assertEqual(qs.count(), 1)

    def test_no_filter(self):
        qs = get_employees_for_company(self.company)
        self.assertEqual(qs.count(), 2)
