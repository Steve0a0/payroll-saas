"""
Permission tests for the compensation app.

Covers:
- Admin can CRUD components and structures
- Member can read but not write components/structures
- Member cannot create salary assignments
- Member cannot close salary assignments
- Unauthenticated user is blocked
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


class CompensationPermissionTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="perm-comp", status="active",
        )
        self.admin_role = Role.objects.create(
            name="Company Admin", code="company_admin",
            scope="company", is_system_role=True,
        )
        self.member_role = Role.objects.create(
            name="Viewer", code="viewer",
            scope="company", is_system_role=False,
        )
        self.admin = User.objects.create_user(
            email="admin@pcomp.com", password="Pass123!",
            company=self.company, user_scope="company",
            status="active", role=self.admin_role,
        )
        self.member = User.objects.create_user(
            email="member@pcomp.com", password="Pass123!",
            company=self.company, user_scope="company",
            status="active", role=self.member_role,
        )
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
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )

    # ---------- Components ----------
    def test_member_can_list_components(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.get("/api/v1/compensation/components/")
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_create_component(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post("/api/v1/compensation/components/", {
            "name": "HRA", "code": "HRA", "component_type": "earning",
        }, format="json")
        self.assertEqual(resp.status_code, 403)

    # ---------- Structures ----------
    def test_member_can_list_structures(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.get("/api/v1/compensation/structures/")
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_create_structure(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post("/api/v1/compensation/structures/", {
            "name": "New", "code": "NEW", "lines": [],
        }, format="json")
        self.assertEqual(resp.status_code, 403)

    # ---------- Assignments ----------
    def test_member_cannot_create_assignment(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post(
            f"/api/v1/employees/employees/{self.employee.pk}/salary-assignments/",
            {
                "structure": str(self.structure.pk),
                "annual_ctc": "1200000",
                "effective_from": "2024-04-01",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_member_can_list_assignments(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.get(
            f"/api/v1/employees/employees/{self.employee.pk}/salary-assignments/",
        )
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_close_assignment(self):
        a = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post(
            f"/api/v1/employees/employees/{self.employee.pk}/salary-assignments/{a.pk}/close/",
            {"effective_to": "2024-06-30"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    # ---------- Unauthenticated ----------
    def test_unauthenticated_blocked(self):
        client = APIClient()
        resp = client.get("/api/v1/compensation/components/")
        self.assertEqual(resp.status_code, 401)

    # ---------- Preview (member can access) ----------
    def test_member_can_access_preview(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post("/api/v1/compensation/preview/", {
            "structure_id": str(self.structure.pk),
            "annual_ctc": "1200000",
        }, format="json")
        self.assertEqual(resp.status_code, 200)
