"""
Tests for AttendanceInput & VariableInput models.
"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from apps.companies.models import Company
from apps.compensation.models import SalaryComponent
from apps.employees.models import Employee

from ..models import (
    AttendanceInput,
    InputSource,
    PayPeriod,
    PayrollCalendar,
    UploadBatch,
    UploadRowError,
    UploadStatus,
    UploadType,
    VariableInput,
)


class AttendanceInputModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="test-att"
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
        att = AttendanceInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            paid_days=Decimal("26.00"),
            lop_days=Decimal("4.00"),
        )
        self.assertEqual(att.source, InputSource.MANUAL)
        self.assertIn("Attendance", str(att))

    def test_unique_per_company_period_employee(self):
        AttendanceInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
        )
        with self.assertRaises(IntegrityError):
            AttendanceInput.objects.create(
                company=self.company,
                pay_period=self.period,
                employee=self.emp,
            )

    def test_different_employee_ok(self):
        emp2 = Employee.objects.create(
            company=self.company,
            employee_id="EMP002",
            first_name="Jane",
            last_name="Doe",
        )
        AttendanceInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
        )
        att2 = AttendanceInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=emp2,
        )
        self.assertIsNotNone(att2.pk)

    def test_clean_negative_paid_days(self):
        att = AttendanceInput(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            paid_days=Decimal("-1"),
        )
        with self.assertRaises(ValidationError):
            att.clean()


class VariableInputModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="test-var"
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
        vi = VariableInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            component=self.comp,
            amount=Decimal("5000.00"),
        )
        self.assertIn("Variable", str(vi))

    def test_unique_per_company_period_employee_component(self):
        VariableInput.objects.create(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            component=self.comp,
            amount=Decimal("5000.00"),
        )
        with self.assertRaises(IntegrityError):
            VariableInput.objects.create(
                company=self.company,
                pay_period=self.period,
                employee=self.emp,
                component=self.comp,
                amount=Decimal("3000.00"),
            )

    def test_clean_negative_amount(self):
        vi = VariableInput(
            company=self.company,
            pay_period=self.period,
            employee=self.emp,
            component=self.comp,
            amount=Decimal("-100"),
        )
        with self.assertRaises(ValidationError):
            vi.clean()


class UploadBatchModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Test Corp", subdomain="test-batch"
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

    def test_create_batch(self):
        batch = UploadBatch.objects.create(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
        )
        self.assertEqual(batch.status, UploadStatus.RECEIVED)
        self.assertEqual(batch.total_rows, 0)

    def test_row_error(self):
        batch = UploadBatch.objects.create(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.VARIABLE_INPUT,
        )
        err = UploadRowError.objects.create(
            batch=batch,
            row_number=2,
            employee_code="EMP099",
            errors=["Unknown employee_id"],
        )
        self.assertEqual(batch.row_errors.count(), 1)
        self.assertIn("Row 2", str(err))
