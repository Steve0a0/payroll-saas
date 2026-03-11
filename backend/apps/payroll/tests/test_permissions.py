"""
Permission tests for the payroll API.

Verifies:
- Admin can CRUD calendars and perform period actions
- Member (non-admin) can only read
- Unauthenticated users get 401
"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company

from ..models import PayrollCalendar

BASE = "/api/v1/payroll"


class PayrollPermissionTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Perm Corp", subdomain="permcorp-payroll", status="active",
        )
        self.admin_role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={
                "name": "Company Admin",
                "scope": "company",
                "is_system_role": True,
            },
        )
        self.member_role, _ = Role.objects.get_or_create(
            code="company_member",
            defaults={
                "name": "Company Member",
                "scope": "company",
                "is_system_role": True,
            },
        )
        self.admin = User.objects.create_user(
            email="admin@perm.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.admin_role,
        )
        self.member = User.objects.create_user(
            email="member@perm.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.member_role,
        )
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(user=self.admin)
        self.member_client = APIClient()
        self.member_client.force_authenticate(user=self.member)
        self.anon_client = APIClient()

        # Create a calendar as admin
        resp = self.admin_client.post(
            f"{BASE}/calendars/",
            {"name": "Monthly", "code": "MON"},
            format="json",
        )
        self.cal_id = resp.data["id"]

    def test_member_can_list_calendars(self):
        resp = self.member_client.get(f"{BASE}/calendars/")
        self.assertEqual(resp.status_code, 200)

    def test_member_cannot_create_calendar(self):
        resp = self.member_client.post(
            f"{BASE}/calendars/",
            {"name": "X", "code": "X"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_member_cannot_update_calendar(self):
        resp = self.member_client.patch(
            f"{BASE}/calendars/{self.cal_id}/",
            {"pay_day": 10},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_member_cannot_delete_calendar(self):
        resp = self.member_client.delete(f"{BASE}/calendars/{self.cal_id}/")
        self.assertEqual(resp.status_code, 403)

    def test_member_cannot_generate_periods(self):
        resp = self.member_client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_member_can_list_periods(self):
        # Generate periods first as admin
        self.admin_client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        resp = self.member_client.get(f"{BASE}/periods/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 12)

    def test_member_cannot_lock_period(self):
        resp = self.admin_client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        period_id = resp.data[0]["id"]
        resp = self.member_client.post(
            f"{BASE}/periods/{period_id}/lock/",
            {},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_unauthenticated_cannot_list(self):
        resp = self.anon_client.get(f"{BASE}/calendars/")
        self.assertEqual(resp.status_code, 401)

    def test_unauthenticated_cannot_list_periods(self):
        resp = self.anon_client.get(f"{BASE}/periods/")
        self.assertEqual(resp.status_code, 401)

    def test_permission_denied_creates_audit_log(self):
        """A 403 response should create an audit log entry."""
        from apps.common.models import AuditLog
        initial_count = AuditLog.objects.filter(action="permission_denied").count()
        self.member_client.post(
            f"{BASE}/calendars/",
            {"name": "X", "code": "X"},
            format="json",
        )
        final_count = AuditLog.objects.filter(action="permission_denied").count()
        self.assertGreater(final_count, initial_count)
