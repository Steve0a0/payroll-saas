"""
Tests for attendance/variable-input service functions
and the period-open guard.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.compensation.models import SalaryComponent
from apps.employees.models import Employee

from ..models import (
    AttendanceInput,
    InputSource,
    PayPeriod,
    PayPeriodStatus,
    PayrollCalendar,
    VariableInput,
)
from ..services import (
    PeriodNotEditableError,
    assert_period_open,
    bulk_upsert_attendance,
    bulk_upsert_variable_inputs,
    create_attendance_input,
    create_variable_input,
    delete_attendance_input,
    delete_variable_input,
    update_attendance_input,
    update_variable_input,
)


class PeriodGuardTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Guard Corp", subdomain="guard-svc"
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON"
        )

    def _make_period(self, status=PayPeriodStatus.OPEN):
        return PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
            status=status,
        )

    def test_open_period_ok(self):
        p = self._make_period(PayPeriodStatus.OPEN)
        assert_period_open(p)  # should not raise

    def test_locked_period_raises(self):
        p = self._make_period(PayPeriodStatus.LOCKED)
        with self.assertRaises(PeriodNotEditableError):
            assert_period_open(p)

    def test_closed_period_raises(self):
        p = self._make_period(PayPeriodStatus.CLOSED)
        with self.assertRaises(PeriodNotEditableError):
            assert_period_open(p)


class AttendanceCRUDTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="CRUD Corp", subdomain="crud-att"
        )
        self.user = User.objects.create_user(
            email="admin@crud.com",
            password="test123!",
            company=self.company,
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON"
        )
        self.period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
        )
        self.emp = Employee.objects.create(
            company=self.company,
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
        )

    def test_create_attendance(self):
        att = create_attendance_input(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            paid_days=Decimal("25"),
            lop_days=Decimal("5"),
            actor=self.user,
        )
        self.assertEqual(att.paid_days, Decimal("25"))
        self.assertEqual(att.source, InputSource.MANUAL)

    def test_update_attendance(self):
        att = create_attendance_input(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            paid_days=Decimal("20"),
            actor=self.user,
        )
        updated = update_attendance_input(
            att,
            data={"paid_days": Decimal("22")},
            actor=self.user,
        )
        self.assertEqual(updated.paid_days, Decimal("22"))

    def test_delete_attendance(self):
        att = create_attendance_input(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            actor=self.user,
        )
        delete_attendance_input(att, actor=self.user)
        self.assertEqual(
            AttendanceInput.objects.filter(pk=att.pk).count(), 0
        )

    def test_create_on_locked_period_raises(self):
        self.period.status = PayPeriodStatus.LOCKED
        self.period.save()
        with self.assertRaises(PeriodNotEditableError):
            create_attendance_input(
                company=self.company,
                pay_period=self.period,
                employee=self.emp,
                actor=self.user,
            )


class BulkAttendanceUpsertTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Bulk Corp", subdomain="bulk-att"
        )
        self.user = User.objects.create_user(
            email="admin@bulk.com",
            password="test123!",
            company=self.company,
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON"
        )
        self.period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
        )
        self.emp1 = Employee.objects.create(
            company=self.company,
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
        )
        self.emp2 = Employee.objects.create(
            company=self.company,
            employee_id="EMP002",
            first_name="Jane",
            last_name="Smith",
        )

    def test_bulk_create(self):
        rows = [
            {
                "employee_id": "EMP001",
                "paid_days": "25",
                "lop_days": "5",
            },
            {
                "employee_id": "EMP002",
                "paid_days": "30",
            },
        ]
        result = bulk_upsert_attendance(
            company=self.company,
            pay_period=self.period,
            rows=rows,
            actor=self.user,
        )
        self.assertEqual(result["created"], 2)
        self.assertEqual(result["updated"], 0)
        self.assertEqual(AttendanceInput.objects.count(), 2)

    def test_bulk_upsert_updates_existing(self):
        AttendanceInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=self.emp1,
            paid_days=Decimal("20"),
        )
        rows = [
            {
                "employee_id": "EMP001",
                "paid_days": "28",
            },
        ]
        result = bulk_upsert_attendance(
            company=self.company,
            pay_period=self.period,
            rows=rows,
            actor=self.user,
        )
        self.assertEqual(result["updated"], 1)
        att = AttendanceInput.objects.get(employee=self.emp1)
        self.assertEqual(att.paid_days, Decimal("28"))


class VariableCRUDTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Var Corp", subdomain="crud-var"
        )
        self.user = User.objects.create_user(
            email="admin@var.com",
            password="test123!",
            company=self.company,
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON"
        )
        self.period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
        )
        self.emp = Employee.objects.create(
            company=self.company,
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
        )
        self.comp = SalaryComponent.objects.create(
            company=self.company,
            name="Bonus",
            code="BONUS",
            component_type="earning",
        )

    def test_create_variable_input(self):
        vi = create_variable_input(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            component=self.comp,
            amount=Decimal("5000"),
            actor=self.user,
        )
        self.assertEqual(vi.amount, Decimal("5000"))

    def test_update_variable_input(self):
        vi = create_variable_input(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            component=self.comp,
            amount=Decimal("5000"),
            actor=self.user,
        )
        updated = update_variable_input(
            vi,
            data={"amount": Decimal("7000")},
            actor=self.user,
        )
        self.assertEqual(updated.amount, Decimal("7000"))

    def test_delete_variable_input(self):
        vi = create_variable_input(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            component=self.comp,
            amount=Decimal("5000"),
            actor=self.user,
        )
        delete_variable_input(vi, actor=self.user)
        self.assertEqual(
            VariableInput.objects.filter(pk=vi.pk).count(), 0
        )

    def test_create_on_locked_period_raises(self):
        self.period.status = PayPeriodStatus.LOCKED
        self.period.save()
        with self.assertRaises(PeriodNotEditableError):
            create_variable_input(
                company=self.company,
                pay_period=self.period,
                employee=self.emp,
                component=self.comp,
                amount=Decimal("5000"),
                actor=self.user,
            )


class BulkVariableUpsertTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="BulkVar Corp", subdomain="bulk-var"
        )
        self.user = User.objects.create_user(
            email="admin@bulkvar.com",
            password="test123!",
            company=self.company,
        )
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON"
        )
        self.period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.cal,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=4,
            period_start=date(2025, 4, 1),
            period_end=date(2025, 4, 30),
            calendar_days=30,
        )
        self.emp = Employee.objects.create(
            company=self.company,
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
        )
        self.comp = SalaryComponent.objects.create(
            company=self.company,
            name="Bonus",
            code="BONUS",
            component_type="earning",
        )

    def test_bulk_create(self):
        rows = [
            {
                "employee_id": "EMP001",
                "component_code": "BONUS",
                "amount": "5000",
            },
        ]
        result = bulk_upsert_variable_inputs(
            company=self.company,
            pay_period=self.period,
            rows=rows,
            actor=self.user,
        )
        self.assertEqual(result["created"], 1)
        self.assertEqual(VariableInput.objects.count(), 1)
