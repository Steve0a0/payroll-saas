"""
Tenant isolation tests for the employees app.

Verifies that Company A cannot read or write Company B's data
across all employee endpoints.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company

from ..models import Department, Employee


class EmployeeTenantIsolationTest(TestCase):
    """Company A admin cannot see or modify Company B employees."""

    def setUp(self):
        # Company A
        self.company_a = Company.objects.create(
            name="Company A", subdomain="tenant-a", status="active",
        )
        self.role_a = Role.objects.create(
            name="Admin A", code="company_admin",
            scope="company", is_system_role=True,
        )
        self.user_a = User.objects.create_user(
            email="admin@a.com", password="Pass123!",
            company=self.company_a, user_scope="company",
            status="active", role=self.role_a,
        )
        self.dept_a = Department.objects.create(
            company=self.company_a, name="Eng A", code="ENG",
        )
        self.emp_a = Employee.objects.create(
            company=self.company_a, employee_id="A001",
            first_name="Alice", last_name="Aa",
        )

        # Company B
        self.company_b = Company.objects.create(
            name="Company B", subdomain="tenant-b", status="active",
        )
        self.role_b = Role.objects.create(
            name="Admin B", code="company_admin_b",
            scope="company", is_system_role=True,
        )
        self.user_b = User.objects.create_user(
            email="admin@b.com", password="Pass123!",
            company=self.company_b, user_scope="company",
            status="active", role=self.role_b,
        )
        self.dept_b = Department.objects.create(
            company=self.company_b, name="Eng B", code="ENG",
        )
        self.emp_b = Employee.objects.create(
            company=self.company_b, employee_id="B001",
            first_name="Bob", last_name="Bb",
        )

    def _client_a(self):
        c = APIClient()
        c.force_authenticate(user=self.user_a)
        return c

    def _client_b(self):
        c = APIClient()
        c.force_authenticate(user=self.user_b)
        return c

    # ---------- Employees ----------
    def test_a_only_sees_own_employees(self):
        resp = self._client_a().get("/api/v1/employees/employees/")
        ids = [e["employee_id"] for e in resp.data["results"]]
        self.assertIn("A001", ids)
        self.assertNotIn("B001", ids)

    def test_b_only_sees_own_employees(self):
        resp = self._client_b().get("/api/v1/employees/employees/")
        ids = [e["employee_id"] for e in resp.data["results"]]
        self.assertIn("B001", ids)
        self.assertNotIn("A001", ids)

    def test_a_cannot_retrieve_b_employee(self):
        resp = self._client_a().get(f"/api/v1/employees/employees/{self.emp_b.pk}/")
        self.assertEqual(resp.status_code, 404)

    def test_a_cannot_update_b_employee(self):
        resp = self._client_a().patch(
            f"/api/v1/employees/employees/{self.emp_b.pk}/",
            {"first_name": "Hacked"}, format="json",
        )
        self.assertEqual(resp.status_code, 404)

    def test_a_cannot_delete_b_employee(self):
        resp = self._client_a().delete(
            f"/api/v1/employees/employees/{self.emp_b.pk}/",
        )
        self.assertEqual(resp.status_code, 404)

    # ---------- Departments ----------
    def test_a_only_sees_own_departments(self):
        resp = self._client_a().get("/api/v1/employees/departments/")
        names = [d["name"] for d in resp.data["results"]]
        self.assertIn("Eng A", names)
        self.assertNotIn("Eng B", names)

    def test_a_cannot_retrieve_b_department(self):
        resp = self._client_a().get(
            f"/api/v1/employees/departments/{self.dept_b.pk}/",
        )
        self.assertEqual(resp.status_code, 404)
