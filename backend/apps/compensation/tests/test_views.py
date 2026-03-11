"""
Comprehensive API tests for the compensation app.

Covers:
- Component CRUD (list, create, update, delete)
- Structure CRUD with nested lines, update with line replacement
- Structure delete
- Salary preview
- Employee salary assignment create, list, retrieve, current
- Assignment close endpoint
- Preview with invalid structure returns 404
"""
from datetime import date
from decimal import Decimal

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


class CompensationAPITestBase(TestCase):
    """Shared setUp for compensation API tests."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-comp-api", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.user = User.objects.create_user(
            email="admin@comptest.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.hra = SalaryComponent.objects.create(
            company=self.company, name="HRA", code="HRA",
            component_type="earning", category="hra",
        )


class ComponentAPITest(CompensationAPITestBase):
    def test_list_components(self):
        resp = self.client.get("/api/v1/compensation/components/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 2)

    def test_create_component(self):
        resp = self.client.post("/api/v1/compensation/components/", {
            "name": "Special Allowance",
            "code": "SA",
            "component_type": "earning",
            "category": "special",
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(SalaryComponent.objects.count(), 3)

    def test_update_component(self):
        resp = self.client.patch(
            f"/api/v1/compensation/components/{self.basic.pk}/",
            {"name": "Basic Pay Updated"}, format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.basic.refresh_from_db()
        self.assertEqual(self.basic.name, "Basic Pay Updated")

    def test_delete_component(self):
        comp = SalaryComponent.objects.create(
            company=self.company, name="Temp", code="TEMP",
            component_type="earning",
        )
        resp = self.client.delete(f"/api/v1/compensation/components/{comp.pk}/")
        self.assertEqual(resp.status_code, 204)


class StructureAPITest(CompensationAPITestBase):
    def test_create_structure_with_lines(self):
        resp = self.client.post("/api/v1/compensation/structures/", {
            "name": "Standard CTC",
            "code": "STD",
            "lines": [
                {"component": str(self.basic.pk), "calc_type": "pct_ctc", "value": "50", "sort_order": 1},
                {"component": str(self.hra.pk), "calc_type": "pct_ctc", "value": "50", "sort_order": 2},
            ],
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(SalaryStructureLine.objects.count(), 2)

    def test_list_structures(self):
        SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        resp = self.client.get("/api/v1/compensation/structures/")
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(resp.data["count"], 1)

    def test_retrieve_structure_includes_lines(self):
        struct = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD2",
        )
        SalaryStructureLine.objects.create(
            structure=struct, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        resp = self.client.get(f"/api/v1/compensation/structures/{struct.pk}/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("lines", resp.data)

    def test_update_structure_replaces_lines(self):
        """PUT/PATCH with lines should replace existing lines."""
        struct = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STDUP",
        )
        SalaryStructureLine.objects.create(
            structure=struct, component=self.basic,
            calc_type="pct_ctc", value=Decimal("50"), sort_order=1,
        )
        resp = self.client.put(
            f"/api/v1/compensation/structures/{struct.pk}/",
            {
                "name": "Updated Std",
                "code": "STDUP",
                "lines": [
                    {"component": str(self.hra.pk), "calc_type": "pct_ctc", "value": "100", "sort_order": 1},
                ],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(struct.lines.count(), 1)
        self.assertEqual(struct.lines.first().component, self.hra)

    def test_delete_structure(self):
        struct = SalaryStructure.objects.create(
            company=self.company, name="Temp", code="TEMPDEL",
        )
        resp = self.client.delete(f"/api/v1/compensation/structures/{struct.pk}/")
        self.assertEqual(resp.status_code, 204)

    def test_list_lines_action(self):
        struct = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STDL",
        )
        SalaryStructureLine.objects.create(
            structure=struct, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        resp = self.client.get(f"/api/v1/compensation/structures/{struct.pk}/lines/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)


class PreviewAPITest(CompensationAPITestBase):
    def test_salary_preview(self):
        structure = SalaryStructure.objects.create(
            company=self.company, name="Preview Struct", code="PREV",
        )
        SalaryStructureLine.objects.create(
            structure=structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        resp = self.client.post("/api/v1/compensation/preview/", {
            "structure_id": str(structure.pk),
            "annual_ctc": "1200000",
        }, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["annual_ctc"], "1200000.00")
        self.assertIn("components", resp.data)
        self.assertIn("totals", resp.data)

    def test_preview_invalid_structure_404(self):
        import uuid
        resp = self.client.post("/api/v1/compensation/preview/", {
            "structure_id": str(uuid.uuid4()),
            "annual_ctc": "1200000",
        }, format="json")
        self.assertEqual(resp.status_code, 404)


class AssignmentAPITest(CompensationAPITestBase):
    def setUp(self):
        super().setUp()
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Standard", code="STD2",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        self.list_url = f"/api/v1/employees/employees/{self.employee.pk}/salary-assignments/"

    def test_create_assignment(self):
        resp = self.client.post(self.list_url, {
            "structure": str(self.structure.pk),
            "annual_ctc": "1200000",
            "effective_from": "2024-04-01",
            "reason": "New hire",
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["annual_ctc"], "1200000.00")

    def test_list_assignments(self):
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )
        resp = self.client.get(self.list_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)

    def test_retrieve_assignment(self):
        a = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )
        resp = self.client.get(f"{self.list_url}{a.pk}/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("breakdown", resp.data)

    def test_current_assignment(self):
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )
        resp = self.client.get(f"{self.list_url}current/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("breakdown", resp.data)

    def test_current_assignment_none_404(self):
        resp = self.client.get(f"{self.list_url}current/")
        self.assertEqual(resp.status_code, 404)

    def test_close_assignment(self):
        a = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )
        resp = self.client.post(
            f"{self.list_url}{a.pk}/close/",
            {"effective_to": "2024-06-30"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        a.refresh_from_db()
        self.assertFalse(a.is_active)
        self.assertEqual(a.effective_to, date(2024, 6, 30))

    def test_close_already_closed_404(self):
        a = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            effective_to=date(2024, 6, 30),
            is_active=False,
        )
        resp = self.client.post(
            f"{self.list_url}{a.pk}/close/",
            {"effective_to": "2024-12-31"},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)
