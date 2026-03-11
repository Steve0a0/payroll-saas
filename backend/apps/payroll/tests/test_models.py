"""
Model-level tests for PayrollCalendar & PayPeriod.
"""
from datetime import date

from django.db import IntegrityError
from django.test import TestCase

from apps.companies.models import Company

from ..models import PayPeriod, PayPeriodStatus, PayrollCalendar, PeriodType


class PayrollCalendarModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-cal"
        )

    def test_create_calendar(self):
        cal = PayrollCalendar.objects.create(
            company=self.company,
            name="Monthly Payroll",
            code="MON",
        )
        self.assertEqual(str(cal), "Monthly Payroll (MON)")
        self.assertEqual(cal.period_type, PeriodType.MONTHLY)
        self.assertTrue(cal.is_active)
        self.assertFalse(cal.is_default)
        self.assertEqual(cal.pay_day, 1)
        self.assertEqual(cal.cutoff_day, 25)

    def test_unique_code_per_company(self):
        PayrollCalendar.objects.create(
            company=self.company, name="Cal A", code="CAL1"
        )
        with self.assertRaises(IntegrityError):
            PayrollCalendar.objects.create(
                company=self.company, name="Cal B", code="CAL1"
            )

    def test_same_code_different_company(self):
        other = Company.objects.create(name="Other", subdomain="other-cal")
        PayrollCalendar.objects.create(
            company=self.company, name="Cal A", code="CAL1"
        )
        cal2 = PayrollCalendar.objects.create(
            company=other, name="Cal A", code="CAL1"
        )
        self.assertEqual(cal2.code, "CAL1")


class PayPeriodModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-per"
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON"
        )

    def test_create_period(self):
        period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
        )
        self.assertEqual(period.status, PayPeriodStatus.OPEN)
        self.assertTrue(period.is_editable)
        self.assertIn("M04", str(period))

    def test_unique_calendar_fy_month(self):
        PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
        )
        with self.assertRaises(IntegrityError):
            PayPeriod.objects.create(
                company=self.company,
                calendar=self.cal,
                financial_year_label="2025-2026",
                fy_start_year=2025,
                month=4,
                period_start=date(2025, 4, 1),
                period_end=date(2025, 4, 30),
                calendar_days=30,
            )

    def test_is_editable_status(self):
        period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=5,
            period_start=date(2025, 5, 1),
            period_end=date(2025, 5, 31),
            calendar_days=31,
        )
        self.assertTrue(period.is_editable)
        period.status = PayPeriodStatus.LOCKED
        self.assertFalse(period.is_editable)
        period.status = PayPeriodStatus.CLOSED
        self.assertFalse(period.is_editable)

    def test_ordering(self):
        """Periods should be ordered by fy_start_year, month."""
        PayPeriod.objects.create(
            company=self.company, calendar=self.cal,
            financial_year_label="2025-2026", fy_start_year=2025,
            month=6, period_start=date(2025, 6, 1),
            period_end=date(2025, 6, 30), calendar_days=30,
        )
        PayPeriod.objects.create(
            company=self.company, calendar=self.cal,
            financial_year_label="2025-2026", fy_start_year=2025,
            month=4, period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30), calendar_days=30,
        )
        periods = list(PayPeriod.objects.filter(calendar=self.cal))
        self.assertEqual(periods[0].month, 4)
        self.assertEqual(periods[1].month, 6)
