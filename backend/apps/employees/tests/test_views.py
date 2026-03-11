"""
Comprehensive API tests for the employees app.

Covers:
- Employee CRUD (list, create, retrieve, update, delete)
- Employee exit endpoint
- Employee change-status endpoint
- Department CRUD
- Filter by status
- Org-chart endpoint
- Nested bank details CRUD
- Nested statutory details
- Sensitive field masking in responses
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company
from apps.compensation.models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)

from ..models import Department, Employee, EmployeeBankDetail, EmployeeStatutoryDetail


class EmployeeAPITest(TestCase):
    """CRUD + custom actions for employees."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-api", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.user = User.objects.create_user(
            email="admin@test.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.dept = Department.objects.create(
            company=self.company, name="Engineering", code="ENG",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_list_employees(self):
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe", department=self.dept,
        )
        resp = self.client.get("/api/v1/employees/employees/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)

    def test_create_employee(self):
        resp = self.client.post("/api/v1/employees/employees/", {
            "employee_id": "EMP002",
            "first_name": "Jane",
            "last_name": "Smith",
            "date_of_joining": "2024-06-01",
            "department": str(self.dept.pk),
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["employee_id"], "EMP002")

    def test_retrieve_employee(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        resp = self.client.get(f"/api/v1/employees/employees/{emp.pk}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["employee_id"], "EMP001")

    def test_update_employee(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        resp = self.client.patch(
            f"/api/v1/employees/employees/{emp.pk}/",
            {"first_name": "Jane"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        emp.refresh_from_db()
        self.assertEqual(emp.first_name, "Jane")

    def test_delete_employee(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        resp = self.client.delete(f"/api/v1/employees/employees/{emp.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Employee.objects.filter(pk=emp.pk).exists())

    def test_filter_by_status(self):
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="Active", last_name="User", status="active",
        )
        Employee.objects.create(
            company=self.company, employee_id="EMP002",
            first_name="Draft", last_name="User", status="draft",
        )
        resp = self.client.get("/api/v1/employees/employees/?status=active")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)

    def test_change_status(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe", status="draft",
        )
        resp = self.client.post(
            f"/api/v1/employees/employees/{emp.pk}/change-status/",
            {"status": "active"}, format="json",
        )
        self.assertEqual(resp.status_code, 200)
        emp.refresh_from_db()
        self.assertEqual(emp.status, "active")

    def test_change_status_invalid(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        resp = self.client.post(
            f"/api/v1/employees/employees/{emp.pk}/change-status/",
            {"status": "invalid_status"}, format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_exit_employee(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
            date_of_joining=date(2024, 1, 1),
            status="active",
        )
        resp = self.client.post(
            f"/api/v1/employees/employees/{emp.pk}/exit/",
            {"date_of_exit": "2024-12-31", "reason": "Resignation"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        emp.refresh_from_db()
        self.assertEqual(emp.status, "terminated")
        self.assertEqual(emp.date_of_exit, date(2024, 12, 31))

    def test_exit_employee_no_date(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe", status="active",
        )
        resp = self.client.post(
            f"/api/v1/employees/employees/{emp.pk}/exit/",
            {}, format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("required", resp.data["detail"].lower())

    def test_exit_employee_invalid_date(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe", status="active",
        )
        resp = self.client.post(
            f"/api/v1/employees/employees/{emp.pk}/exit/",
            {"date_of_exit": "not-a-date"}, format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_org_chart(self):
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe", status="active",
        )
        resp = self.client.get("/api/v1/employees/employees/org-chart/")
        self.assertEqual(resp.status_code, 200)
        self.assertIsInstance(resp.data, list)
        self.assertEqual(len(resp.data), 1)


class DepartmentAPITest(TestCase):
    """CRUD for departments."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-dept-api", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.user = User.objects.create_user(
            email="admin@depttest.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_list_departments(self):
        Department.objects.create(company=self.company, name="HR", code="HR")
        resp = self.client.get("/api/v1/employees/departments/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)

    def test_create_department(self):
        resp = self.client.post("/api/v1/employees/departments/", {
            "name": "Finance", "code": "FIN",
        }, format="json")
        self.assertEqual(resp.status_code, 201)

    def test_update_department(self):
        dept = Department.objects.create(company=self.company, name="HR", code="HR")
        resp = self.client.patch(
            f"/api/v1/employees/departments/{dept.pk}/",
            {"name": "Human Resources"}, format="json",
        )
        self.assertEqual(resp.status_code, 200)
        dept.refresh_from_db()
        self.assertEqual(dept.name, "Human Resources")

    def test_delete_department(self):
        dept = Department.objects.create(company=self.company, name="HR", code="HR")
        resp = self.client.delete(f"/api/v1/employees/departments/{dept.pk}/")
        self.assertEqual(resp.status_code, 204)


class BankDetailAPITest(TestCase):
    """Nested bank detail CRUD + masking."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-bank-api", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.user = User.objects.create_user(
            email="admin@banktest.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.base_url = f"/api/v1/employees/employees/{self.emp.pk}/bank-details/"

    def test_create_bank_detail(self):
        resp = self.client.post(self.base_url, {
            "bank_name": "HDFC",
            "account_number": "1234567890",
            "ifsc_code": "HDFC0001234",
            "is_primary": True,
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertIn("masked_account_number", resp.data)
        # account_number should NOT be in response (write_only)
        self.assertNotIn("account_number", resp.data)

    def test_list_bank_details(self):
        EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="HDFC", account_number="1234567890",
        )
        resp = self.client.get(self.base_url)
        self.assertEqual(resp.status_code, 200)
        results = resp.data["results"] if isinstance(resp.data, dict) else resp.data
        self.assertEqual(len(results), 1)
        self.assertIn("masked_account_number", results[0])

    def test_masked_account_number_format(self):
        EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="HDFC", account_number="1234567890",
        )
        resp = self.client.get(self.base_url)
        results = resp.data["results"] if isinstance(resp.data, dict) else resp.data
        masked = results[0]["masked_account_number"]
        self.assertTrue(masked.startswith("XXXXX"), f"Expected masking, got: {masked}")
        self.assertTrue(masked.endswith("7890"))


class StatutoryDetailAPITest(TestCase):
    """Statutory detail endpoint + sensitive field masking."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-stat-api", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.user = User.objects.create_user(
            email="admin@stattest.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.url = f"/api/v1/employees/employees/{self.emp.pk}/statutory/"

    def test_get_returns_empty_if_not_exists(self):
        """GET should return empty statutory data without creating a DB record."""
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(EmployeeStatutoryDetail.objects.filter(employee=self.emp).exists())

    def test_patch_creates_if_not_exists(self):
        """PATCH should auto-create statutory record when none exists."""
        resp = self.client.patch(self.url, {
            "pan": "ABCDE1234F",
        }, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(EmployeeStatutoryDetail.objects.filter(employee=self.emp).exists())

    def test_update_statutory(self):
        resp = self.client.patch(self.url, {
            "pan": "ABCDE1234F",
            "aadhaar": "123456789012",
        }, format="json")
        self.assertEqual(resp.status_code, 200)
        # PAN and aadhaar should be write-only, masked versions returned
        self.assertNotIn("pan", resp.data)
        self.assertNotIn("aadhaar", resp.data)
        self.assertIn("masked_pan", resp.data)
        self.assertIn("masked_aadhaar", resp.data)

    def test_masked_pan_format(self):
        # Use update_or_create since get_or_create in the view may have created an empty record
        EmployeeStatutoryDetail.objects.update_or_create(
            employee=self.emp, defaults={"pan": "ABCDE1234F"},
        )
        resp = self.client.get(self.url)
        masked_pan = resp.data.get("masked_pan", "")
        self.assertTrue(masked_pan.endswith("1234F") or masked_pan.endswith("234F"),
                        f"PAN masking unexpected: {masked_pan}")

    def test_masked_aadhaar_format(self):
        # Use update_or_create since get_or_create in the view may have created an empty record
        EmployeeStatutoryDetail.objects.update_or_create(
            employee=self.emp, defaults={"aadhaar": "123456789012"},
        )
        resp = self.client.get(self.url)
        masked_aadhaar = resp.data.get("masked_aadhaar", "")
        self.assertTrue("XXXX" in masked_aadhaar, f"Aadhaar masking unexpected: {masked_aadhaar}")
