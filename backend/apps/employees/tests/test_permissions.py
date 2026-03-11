"""
Permission tests for the employees app.

Covers:
- Admin (company_admin role) has full CRUD
- Member (non-admin role) can read but not write
- Unauthenticated user is blocked entirely
"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company

from ..models import Department, Employee


class EmployeePermissionTest(TestCase):
    """Test ReadAnyWriteAdmin permission enforcement on employee endpoints."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="perm-emp", status="active",
        )
        # Admin role
        self.admin_role = Role.objects.create(
            name="Company Admin", code="company_admin",
            scope="company", is_system_role=True,
        )
        # Non-admin role (member)
        self.member_role = Role.objects.create(
            name="Viewer", code="viewer",
            scope="company", is_system_role=False,
        )
        # Admin user
        self.admin = User.objects.create_user(
            email="admin@perm.com", password="Pass123!",
            company=self.company, user_scope="company",
            status="active", role=self.admin_role,
        )
        # Member user
        self.member = User.objects.create_user(
            email="member@perm.com", password="Pass123!",
            company=self.company, user_scope="company",
            status="active", role=self.member_role,
        )
        self.dept = Department.objects.create(
            company=self.company, name="Engineering", code="ENG",
        )
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )

    # ---------- LIST (read) ----------
    def test_admin_can_list_employees(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)
        resp = client.get("/api/v1/employees/employees/")
        self.assertEqual(resp.status_code, 200)

    def test_member_can_list_employees(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.get("/api/v1/employees/employees/")
        self.assertEqual(resp.status_code, 200)

    # ---------- CREATE (write) ----------
    def test_admin_can_create_employee(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)
        resp = client.post("/api/v1/employees/employees/", {
            "employee_id": "NEW001",
            "first_name": "New",
            "last_name": "Person",
        }, format="json")
        self.assertEqual(resp.status_code, 201)

    def test_member_cannot_create_employee(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post("/api/v1/employees/employees/", {
            "employee_id": "NEW002",
            "first_name": "Should",
            "last_name": "Fail",
        }, format="json")
        self.assertEqual(resp.status_code, 403)

    # ---------- UPDATE (write) ----------
    def test_admin_can_update_employee(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)
        resp = client.patch(
            f"/api/v1/employees/employees/{self.emp.pk}/",
            {"first_name": "Updated"}, format="json",
        )
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_update_employee(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.patch(
            f"/api/v1/employees/employees/{self.emp.pk}/",
            {"first_name": "Blocked"}, format="json",
        )
        self.assertEqual(resp.status_code, 403)

    # ---------- DELETE (write) ----------
    def test_member_cannot_delete_employee(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.delete(f"/api/v1/employees/employees/{self.emp.pk}/")
        self.assertEqual(resp.status_code, 403)

    # ---------- Unauthenticated ----------
    def test_unauthenticated_blocked(self):
        client = APIClient()
        resp = client.get("/api/v1/employees/employees/")
        self.assertEqual(resp.status_code, 401)

    # ---------- Department permissions ----------
    def test_member_can_list_departments(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.get("/api/v1/employees/departments/")
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_create_department(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post("/api/v1/employees/departments/", {
            "name": "Finance", "code": "FIN",
        }, format="json")
        self.assertEqual(resp.status_code, 403)

    # ---------- Change-status requires admin ----------
    def test_member_cannot_change_status(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post(
            f"/api/v1/employees/employees/{self.emp.pk}/change-status/",
            {"status": "active"}, format="json",
        )
        self.assertEqual(resp.status_code, 403)

    # ---------- Exit requires admin ----------
    def test_member_cannot_exit_employee(self):
        client = APIClient()
        client.force_authenticate(user=self.member)
        resp = client.post(
            f"/api/v1/employees/employees/{self.emp.pk}/exit/",
            {"date_of_exit": "2024-12-31"}, format="json",
        )
        self.assertEqual(resp.status_code, 403)
