"""
Tests for payroll services: FY generation and status transitions.
"""
from datetime import date

from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company

from ..models import PayPeriod, PayPeriodStatus, PayrollCalendar
from ..services import (
    TransitionError,
    close_period,
    generate_periods,
    get_available_fy_years,
    get_generated_fy_years,
    lock_period,
    unlock_period,
)


class GeneratePeriodsTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-gen"
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company,
            name="Monthly Payroll",
            code="MON",
            country_code="IN",
        )

    def test_generate_india_fy(self):
        """India FY 2025-2026: 12 periods Apr 2025 → Mar 2026."""
        periods = generate_periods(self.cal, 2025)
        self.assertEqual(len(periods), 12)

        # First period is April 2025
        first = periods[0]
        self.assertEqual(first.month, 4)
        self.assertEqual(first.period_start, date(2025, 4, 1))
        self.assertEqual(first.period_end, date(2025, 4, 30))
        self.assertEqual(first.calendar_days, 30)
        self.assertEqual(first.financial_year_label, "2025-2026")
        self.assertEqual(first.fy_start_year, 2025)
        self.assertEqual(first.status, PayPeriodStatus.OPEN)

        # Last period is March 2026
        last = periods[11]
        self.assertEqual(last.month, 3)
        self.assertEqual(last.period_start, date(2026, 3, 1))
        self.assertEqual(last.period_end, date(2026, 3, 31))
        self.assertEqual(last.calendar_days, 31)

    def test_generate_calendar_year_fy(self):
        """Non-India calendar: Jan → Dec of same year."""
        cal_us = PayrollCalendar.objects.create(
            company=self.company,
            name="US Calendar",
            code="US",
            country_code="US",
        )
        periods = generate_periods(cal_us, 2025)
        self.assertEqual(len(periods), 12)
        self.assertEqual(periods[0].month, 1)
        self.assertEqual(periods[0].period_start, date(2025, 1, 1))
        self.assertEqual(periods[11].month, 12)
        self.assertEqual(periods[11].period_end, date(2025, 12, 31))
        self.assertEqual(periods[0].financial_year_label, "2025")

    def test_feb_leap_year(self):
        """Feb in a leap year should have 29 days."""
        periods = generate_periods(self.cal, 2023)  # FY 2023-2024
        # Feb 2024 is a leap year
        feb = [p for p in periods if p.month == 2][0]
        self.assertEqual(feb.period_end, date(2024, 2, 29))
        self.assertEqual(feb.calendar_days, 29)

    def test_feb_non_leap_year(self):
        """Feb in a non-leap year should have 28 days."""
        periods = generate_periods(self.cal, 2024)  # FY 2024-2025
        feb = [p for p in periods if p.month == 2][0]
        self.assertEqual(feb.period_end, date(2025, 2, 28))
        self.assertEqual(feb.calendar_days, 28)

    def test_duplicate_generation_raises(self):
        generate_periods(self.cal, 2025)
        with self.assertRaises(ValueError) as ctx:
            generate_periods(self.cal, 2025)
        self.assertIn("already exist", str(ctx.exception))

    def test_all_periods_belong_to_same_company(self):
        periods = generate_periods(self.cal, 2025)
        for p in periods:
            self.assertEqual(p.company_id, self.company.pk)

    def test_periods_saved_to_db(self):
        generate_periods(self.cal, 2025)
        self.assertEqual(
            PayPeriod.objects.filter(calendar=self.cal, fy_start_year=2025).count(),
            12,
        )


class StatusTransitionTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-trans"
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON", country_code="IN",
        )
        self.user = User.objects.create_user(
            email="admin@trans.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
        )
        periods = generate_periods(self.cal, 2025)
        self.period = periods[0]  # April 2025, OPEN

    def test_lock_open_period(self):
        result = lock_period(self.period, actor=self.user)
        self.assertEqual(result.status, PayPeriodStatus.LOCKED)
        self.assertIsNotNone(result.locked_at)
        self.assertEqual(result.locked_by, self.user)

    def test_lock_locked_period_raises(self):
        lock_period(self.period, actor=self.user)
        with self.assertRaises(TransitionError):
            lock_period(self.period, actor=self.user)

    def test_lock_closed_period_raises(self):
        lock_period(self.period, actor=self.user)
        close_period(self.period, actor=self.user)
        with self.assertRaises(TransitionError):
            lock_period(self.period, actor=self.user)

    def test_unlock_locked_period(self):
        lock_period(self.period, actor=self.user)
        result = unlock_period(self.period, actor=self.user)
        self.assertEqual(result.status, PayPeriodStatus.OPEN)
        self.assertIsNone(result.locked_at)
        self.assertIsNone(result.locked_by)

    def test_unlock_open_period_raises(self):
        with self.assertRaises(TransitionError):
            unlock_period(self.period, actor=self.user)

    def test_unlock_closed_period_raises(self):
        lock_period(self.period, actor=self.user)
        close_period(self.period, actor=self.user)
        with self.assertRaises(TransitionError):
            unlock_period(self.period, actor=self.user)

    def test_close_locked_period(self):
        lock_period(self.period, actor=self.user)
        result = close_period(self.period, actor=self.user)
        self.assertEqual(result.status, PayPeriodStatus.CLOSED)
        self.assertIsNotNone(result.closed_at)
        self.assertEqual(result.closed_by, self.user)

    def test_close_open_period_raises(self):
        """Cannot close directly from OPEN — must lock first."""
        with self.assertRaises(TransitionError):
            close_period(self.period, actor=self.user)

    def test_close_closed_period_raises(self):
        lock_period(self.period, actor=self.user)
        close_period(self.period, actor=self.user)
        with self.assertRaises(TransitionError):
            close_period(self.period, actor=self.user)

    def test_lock_with_notes(self):
        result = lock_period(self.period, actor=self.user, notes="Quarter end lock")
        self.assertEqual(result.notes, "Quarter end lock")

    def test_full_lifecycle(self):
        """OPEN → LOCKED → CLOSED is the happy path."""
        self.assertEqual(self.period.status, PayPeriodStatus.OPEN)
        lock_period(self.period, actor=self.user)
        self.assertEqual(self.period.status, PayPeriodStatus.LOCKED)
        close_period(self.period, actor=self.user)
        self.assertEqual(self.period.status, PayPeriodStatus.CLOSED)

    def test_lock_unlock_relock_close(self):
        """OPEN → LOCKED → OPEN → LOCKED → CLOSED."""
        lock_period(self.period, actor=self.user)
        unlock_period(self.period, actor=self.user)
        self.assertEqual(self.period.status, PayPeriodStatus.OPEN)
        lock_period(self.period, actor=self.user)
        close_period(self.period, actor=self.user)
        self.assertEqual(self.period.status, PayPeriodStatus.CLOSED)


class HelperFunctionsTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="testcorp-help"
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON", country_code="IN",
        )

    def test_get_generated_fy_years_empty(self):
        self.assertEqual(get_generated_fy_years(self.cal), [])

    def test_get_generated_fy_years(self):
        generate_periods(self.cal, 2025)
        generate_periods(self.cal, 2024)
        years = get_generated_fy_years(self.cal)
        self.assertEqual(years, [2024, 2025])

    def test_get_available_fy_years_excludes_generated(self):
        """Available years should not include already-generated FYs."""
        available_before = get_available_fy_years(self.cal)
        self.assertTrue(len(available_before) > 0)

        # Generate one of them
        fy = available_before[0]
        generate_periods(self.cal, fy)
        available_after = get_available_fy_years(self.cal)
        self.assertNotIn(fy, available_after)
