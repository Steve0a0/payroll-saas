"""
Tenant isolation tests for payroll.

Verifies that Company A's admin cannot see or modify Company B's calendars or periods.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company

from ..models import PayrollCalendar

BASE = "/api/v1/payroll"


class PayrollTenantIsolationTest(TestCase):
    def setUp(self):
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={
                "name": "Company Admin",
                "scope": "company",
                "is_system_role": True,
            },
        )

        # Company A
        self.company_a = Company.objects.create(
            name="Company A", subdomain="comp-a-payroll", status="active",
        )
        self.user_a = User.objects.create_user(
            email="admin@compa.com",
            password="TestPass123!",
            company=self.company_a,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        # Company B
        self.company_b = Company.objects.create(
            name="Company B", subdomain="comp-b-payroll", status="active",
        )
        self.user_b = User.objects.create_user(
            email="admin@compb.com",
            password="TestPass123!",
            company=self.company_b,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

        # Company A creates a calendar with periods
        resp = self.client_a.post(
            f"{BASE}/calendars/",
            {"name": "A Monthly", "code": "AMON"},
            format="json",
        )
        self.cal_a_id = resp.data["id"]
        resp = self.client_a.post(
            f"{BASE}/calendars/{self.cal_a_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        self.period_a_id = resp.data[0]["id"]

    def test_company_b_cannot_see_a_calendars(self):
        resp = self.client_b.get(f"{BASE}/calendars/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 0)

    def test_company_b_cannot_retrieve_a_calendar(self):
        resp = self.client_b.get(f"{BASE}/calendars/{self.cal_a_id}/")
        self.assertEqual(resp.status_code, 404)

    def test_company_b_cannot_update_a_calendar(self):
        resp = self.client_b.patch(
            f"{BASE}/calendars/{self.cal_a_id}/",
            {"name": "Hacked"},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)

    def test_company_b_cannot_see_a_periods(self):
        resp = self.client_b.get(f"{BASE}/periods/")
        self.assertEqual(resp.data["count"], 0)

    def test_company_b_cannot_lock_a_period(self):
        resp = self.client_b.post(
            f"{BASE}/periods/{self.period_a_id}/lock/",
            {},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)

    def test_company_b_cannot_generate_on_a_calendar(self):
        resp = self.client_b.post(
            f"{BASE}/calendars/{self.cal_a_id}/generate-periods/",
            {"fy_start_year": 2026},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)
