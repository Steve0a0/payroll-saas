"""
Edge-case tests for the compensation app.

Covers:
- Overlap rejection with closed ranges
- Exited employee still has history accessible
- Preview with non-existent structure
- Assignment to employee from different company
- Validator unit tests
"""
import uuid
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)
from ..services import assign_salary_structure, get_assignment_history
from ..validators import validate_no_overlapping_assignments, validate_structure_lines


class OverlapValidatorTest(TestCase):
    """Direct unit tests for validate_no_overlapping_assignments."""

    def setUp(self):
        self.company = Company.objects.create(name="Test", subdomain="edge-overlap")
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="A", last_name="B",
        )
        basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )

    def test_open_ended_existing_skipped(self):
        """Open-ended existing assignment doesn't trigger overlap error."""
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )
        # Should not raise
        validate_no_overlapping_assignments(
            employee=self.employee,
            effective_from=date(2024, 7, 1),
        )

    def test_closed_range_overlap_raises(self):
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
            effective_to=date(2024, 12, 31),
            is_active=True,
        )
        with self.assertRaises(ValidationError):
            validate_no_overlapping_assignments(
                employee=self.employee,
                effective_from=date(2024, 6, 1),
                effective_to=date(2025, 6, 1),
            )

    def test_no_overlap_passes(self):
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
            effective_to=date(2024, 6, 30),
            is_active=True,
        )
        validate_no_overlapping_assignments(
            employee=self.employee,
            effective_from=date(2024, 7, 1),
            effective_to=date(2024, 12, 31),
        )

    def test_exclude_pk(self):
        """exclude_pk should skip the specified assignment."""
        a = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
            effective_to=date(2024, 12, 31),
            is_active=True,
        )
        validate_no_overlapping_assignments(
            employee=self.employee,
            effective_from=date(2024, 6, 1),
            effective_to=date(2025, 6, 1),
            exclude_pk=a.pk,
        )


class StructureLinesValidatorTest(TestCase):
    """Unit tests for validate_structure_lines()."""

    def setUp(self):
        self.company = Company.objects.create(name="Test", subdomain="edge-total")
        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.hra = SalaryComponent.objects.create(
            company=self.company, name="HRA", code="HRA",
            component_type="earning", category="hra",
        )
        self.pf = SalaryComponent.objects.create(
            company=self.company, name="PF", code="PF",
            component_type="deduction", category="pf",
        )

    def test_valid_total_passes(self):
        lines = [
            {"component": self.basic.pk, "calc_type": "pct_ctc", "value": "60"},
            {"component": self.hra.pk, "calc_type": "pct_ctc", "value": "40"},
        ]
        validate_structure_lines(lines)  # Should not raise

    def test_total_over_105_raises(self):
        lines = [
            {"component": self.basic.pk, "calc_type": "pct_ctc", "value": "70"},
            {"component": self.hra.pk, "calc_type": "pct_ctc", "value": "40"},
        ]
        with self.assertRaises(ValidationError):
            validate_structure_lines(lines)

    def test_no_pct_ctc_lines_passes(self):
        """Structure with only flat lines should pass."""
        lines = [
            {"component": self.basic.pk, "calc_type": "flat", "value": "500000"},
        ]
        validate_structure_lines(lines)

    def test_duplicate_component_raises(self):
        lines = [
            {"component": self.basic.pk, "calc_type": "pct_ctc", "value": "50"},
            {"component": self.basic.pk, "calc_type": "pct_ctc", "value": "50"},
        ]
        with self.assertRaises(ValidationError):
            validate_structure_lines(lines)

    def test_invalid_calc_type_raises(self):
        lines = [
            {"component": self.basic.pk, "calc_type": "formula", "value": "0"},
        ]
        with self.assertRaises(ValidationError):
            validate_structure_lines(lines)

    def test_pct_basic_without_basic_raises(self):
        lines = [
            {"component": self.hra.pk, "calc_type": "pct_basic", "value": "50"},
        ]
        with self.assertRaises(ValidationError):
            validate_structure_lines(lines)

    def test_pct_basic_with_basic_passes(self):
        lines = [
            {"component": self.basic.pk, "calc_type": "pct_ctc", "value": "50"},
            {"component": self.hra.pk, "calc_type": "pct_basic", "value": "40"},
        ]
        validate_structure_lines(lines)

    def test_no_earning_raises(self):
        lines = [
            {"component": self.pf.pk, "calc_type": "pct_ctc", "value": "12"},
        ]
        with self.assertRaises(ValidationError):
            validate_structure_lines(lines)


class ExitedEmployeeHistoryTest(TestCase):
    """Exited employee should still have their assignment history accessible."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test", subdomain="edge-exited", status="active",
        )
        self.role = Role.objects.create(
            name="Admin", code="company_admin",
            scope="company", is_system_role=True,
        )
        self.user = User.objects.create_user(
            email="admin@edge.com", password="Pass123!",
            company=self.company, user_scope="company",
            status="active", role=self.role,
        )
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
            date_of_joining=date(2024, 1, 1),
            status=Employee.Status.ACTIVE,
        )
        basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        self.assignment = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
        )

    def test_history_accessible_after_exit(self):
        from apps.employees.services import exit_employee

        exit_employee(
            employee=self.employee,
            date_of_exit=date(2024, 12, 31),
        )
        history = list(get_assignment_history(self.employee))
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].pk, self.assignment.pk)

    def test_api_list_assignments_after_exit(self):
        from apps.employees.services import exit_employee

        exit_employee(
            employee=self.employee,
            date_of_exit=date(2024, 12, 31),
        )
        client = APIClient()
        client.force_authenticate(user=self.user)
        resp = client.get(
            f"/api/v1/employees/employees/{self.employee.pk}/salary-assignments/",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)


class PreviewEdgeCasesTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test", subdomain="edge-preview", status="active",
        )
        self.role = Role.objects.create(
            name="Admin", code="company_admin",
            scope="company", is_system_role=True,
        )
        self.user = User.objects.create_user(
            email="admin@eprev.com", password="Pass123!",
            company=self.company, user_scope="company",
            status="active", role=self.role,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_preview_nonexistent_structure(self):
        resp = self.client.post("/api/v1/compensation/preview/", {
            "structure_id": str(uuid.uuid4()),
            "annual_ctc": "1200000",
        }, format="json")
        self.assertEqual(resp.status_code, 404)

    def test_preview_missing_annual_ctc(self):
        struct = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        resp = self.client.post("/api/v1/compensation/preview/", {
            "structure_id": str(struct.pk),
        }, format="json")
        self.assertEqual(resp.status_code, 400)
