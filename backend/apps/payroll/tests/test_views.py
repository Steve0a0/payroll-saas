"""
API tests for the payroll app.

Covers:
- Calendar CRUD (list, create, update, delete)
- FY period generation via calendar action
- Available / generated FY year endpoints
- Period list with filters
- Period lock / unlock / close actions
- Invalid transitions
"""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company

from ..models import PayPeriod, PayPeriodStatus, PayrollCalendar


BASE = "/api/v1/payroll"


class PayrollAPITestBase(TestCase):
    """Shared setUp for payroll API tests."""

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-payroll-api", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={
                "name": "Company Admin",
                "scope": "company",
                "is_system_role": True,
            },
        )
        self.user = User.objects.create_user(
            email="admin@payrolltest.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)


class CalendarAPITest(PayrollAPITestBase):
    def test_list_calendars_empty(self):
        resp = self.client.get(f"{BASE}/calendars/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 0)

    def test_create_calendar(self):
        resp = self.client.post(
            f"{BASE}/calendars/",
            {
                "name": "Monthly Payroll",
                "code": "MON",
                "country_code": "IN",
                "pay_day": 1,
                "cutoff_day": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["code"], "MON")
        self.assertEqual(str(resp.data["created_by"]), str(self.user.pk))
        self.assertEqual(PayrollCalendar.objects.count(), 1)

    def test_create_duplicate_code_fails(self):
        self.client.post(
            f"{BASE}/calendars/",
            {"name": "Cal A", "code": "MON", "country_code": "IN"},
            format="json",
        )
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Cal B", "code": "MON", "country_code": "IN"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_update_calendar(self):
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Cal", "code": "MON"},
            format="json",
        )
        cal_id = resp.data["id"]
        resp = self.client.patch(
            f"{BASE}/calendars/{cal_id}/",
            {"pay_day": 15},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["pay_day"], 15)

    def test_delete_calendar(self):
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Cal", "code": "MON"},
            format="json",
        )
        cal_id = resp.data["id"]
        resp = self.client.delete(f"{BASE}/calendars/{cal_id}/")
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(PayrollCalendar.objects.count(), 0)

    def test_delete_calendar_with_open_periods_allowed(self):
        """DELETE should succeed when all periods are OPEN."""
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Del Cal", "code": "DEL"},
            format="json",
        )
        cal_id = resp.data["id"]
        self.client.post(
            f"{BASE}/calendars/{cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        resp = self.client.delete(f"{BASE}/calendars/{cal_id}/")
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(PayrollCalendar.objects.count(), 0)
        self.assertEqual(PayPeriod.objects.count(), 0)

    def test_delete_calendar_with_locked_period_blocked(self):
        """DELETE must be blocked when any period is LOCKED."""
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Lock Cal", "code": "LCK"},
            format="json",
        )
        cal_id = resp.data["id"]
        resp = self.client.post(
            f"{BASE}/calendars/{cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        period_id = resp.data[0]["id"]
        self.client.post(f"{BASE}/periods/{period_id}/lock/", {}, format="json")
        resp = self.client.delete(f"{BASE}/calendars/{cal_id}/")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Cannot delete", str(resp.data))
        # Calendar & periods still intact
        self.assertEqual(PayrollCalendar.objects.count(), 1)
        self.assertEqual(PayPeriod.objects.count(), 12)

    def test_delete_calendar_with_closed_period_blocked(self):
        """DELETE must be blocked when any period is CLOSED."""
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Close Cal", "code": "CLS"},
            format="json",
        )
        cal_id = resp.data["id"]
        resp = self.client.post(
            f"{BASE}/calendars/{cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        period_id = resp.data[0]["id"]
        self.client.post(f"{BASE}/periods/{period_id}/lock/", {}, format="json")
        self.client.post(f"{BASE}/periods/{period_id}/close/", {}, format="json")
        resp = self.client.delete(f"{BASE}/calendars/{cal_id}/")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Cannot delete", str(resp.data))

    def test_delete_calendar_creates_audit_log(self):
        """Successful deletion should create an audit log entry."""
        from apps.common.models import AuditLog
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Audit Cal", "code": "AUD"},
            format="json",
        )
        cal_id = resp.data["id"]
        self.client.delete(f"{BASE}/calendars/{cal_id}/")
        self.assertTrue(
            AuditLog.objects.filter(
                action="calendar_deleted",
                target_id=cal_id,
            ).exists()
        )

    def test_invalid_pay_day(self):
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Cal", "code": "CAL", "pay_day": 31},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_invalid_cutoff_day(self):
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Cal", "code": "CAL", "cutoff_day": 0},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)


class GeneratePeriodsAPITest(PayrollAPITestBase):
    def setUp(self):
        super().setUp()
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Monthly", "code": "MON", "country_code": "IN"},
            format="json",
        )
        self.cal_id = resp.data["id"]

    def test_generate_periods(self):
        resp = self.client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(len(resp.data), 12)
        # First period should be April
        self.assertEqual(resp.data[0]["month"], 4)

    def test_generate_duplicate_fy_fails(self):
        self.client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        resp = self.client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("already exist", resp.data["detail"])

    def test_available_fy_years(self):
        resp = self.client.get(
            f"{BASE}/calendars/{self.cal_id}/available-fy-years/"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("years", resp.data)
        self.assertTrue(len(resp.data["years"]) > 0)

    def test_generated_fy_years_empty(self):
        resp = self.client.get(
            f"{BASE}/calendars/{self.cal_id}/generated-fy-years/"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["years"], [])

    def test_generated_fy_years_after_generate(self):
        self.client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        resp = self.client.get(
            f"{BASE}/calendars/{self.cal_id}/generated-fy-years/"
        )
        self.assertEqual(resp.data["years"], [2025])


class PeriodAPITest(PayrollAPITestBase):
    def setUp(self):
        super().setUp()
        resp = self.client.post(
            f"{BASE}/calendars/",
            {"name": "Monthly", "code": "MON", "country_code": "IN"},
            format="json",
        )
        self.cal_id = resp.data["id"]
        resp = self.client.post(
            f"{BASE}/calendars/{self.cal_id}/generate-periods/",
            {"fy_start_year": 2025},
            format="json",
        )
        self.period_id = resp.data[0]["id"]  # April 2025

    def test_list_periods(self):
        resp = self.client.get(f"{BASE}/periods/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 12)

    def test_filter_by_calendar(self):
        resp = self.client.get(f"{BASE}/periods/?calendar={self.cal_id}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 12)

    def test_filter_by_fy(self):
        resp = self.client.get(f"{BASE}/periods/?fy_start_year=2025")
        self.assertEqual(resp.data["count"], 12)

    def test_filter_by_status(self):
        resp = self.client.get(f"{BASE}/periods/?status=open")
        self.assertEqual(resp.data["count"], 12)
        resp = self.client.get(f"{BASE}/periods/?status=locked")
        self.assertEqual(resp.data["count"], 0)

    def test_retrieve_period(self):
        resp = self.client.get(f"{BASE}/periods/{self.period_id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["month"], 4)
        self.assertTrue(resp.data["is_editable"])

    def test_lock_period(self):
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/lock/", {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "locked")
        self.assertFalse(resp.data["is_editable"])
        self.assertIsNotNone(resp.data["locked_at"])

    def test_lock_with_notes(self):
        resp = self.client.post(
            f"{BASE}/periods/{self.period_id}/lock/",
            {"notes": "Month-end lock"},
            format="json",
        )
        self.assertEqual(resp.data["notes"], "Month-end lock")

    def test_unlock_locked_period(self):
        self.client.post(f"{BASE}/periods/{self.period_id}/lock/", {}, format="json")
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/unlock/", {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "open")

    def test_unlock_open_period_fails(self):
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/unlock/", {}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_close_locked_period(self):
        self.client.post(f"{BASE}/periods/{self.period_id}/lock/", {}, format="json")
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/close/", {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "closed")
        self.assertIsNotNone(resp.data["closed_at"])

    def test_close_open_period_fails(self):
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/close/", {}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_close_closed_period_fails(self):
        self.client.post(f"{BASE}/periods/{self.period_id}/lock/", {}, format="json")
        self.client.post(f"{BASE}/periods/{self.period_id}/close/", {}, format="json")
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/close/", {}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_lock_closed_period_fails(self):
        self.client.post(f"{BASE}/periods/{self.period_id}/lock/", {}, format="json")
        self.client.post(f"{BASE}/periods/{self.period_id}/close/", {}, format="json")
        resp = self.client.post(f"{BASE}/periods/{self.period_id}/lock/", {}, format="json")
        self.assertEqual(resp.status_code, 400)
