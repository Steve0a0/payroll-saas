"""
Tests for CSV import processing services.
"""
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.compensation.models import SalaryComponent
from apps.employees.models import Employee

from ..imports import (
    create_upload_batch,
    generate_error_report_csv,
    process_attendance_csv,
    process_variable_input_csv,
)
from ..models import (
    AttendanceInput,
    PayPeriod,
    PayPeriodStatus,
    PayrollCalendar,
    UploadBatch,
    UploadRowError,
    UploadStatus,
    UploadType,
    VariableInput,
)


class AttendanceCSVImportTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Import Corp", subdomain="import-att"
        )
        self.user = User.objects.create_user(
            email="admin@import.com",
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

    def _csv_bytes(self, content: str) -> SimpleUploadedFile:
        return SimpleUploadedFile(
            "attendance.csv",
            content.encode("utf-8"),
            content_type="text/csv",
        )

    def test_valid_attendance_csv(self):
        csv = (
            "employee_id,paid_days,lop_days,overtime_hours,"
            "shift_allowance_amount\n"
            "EMP001,25,5,10,500\n"
            "EMP002,30,0,0,0\n"
        )
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_attendance_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.IMPORTED)
        self.assertEqual(batch.total_rows, 2)
        self.assertEqual(batch.success_rows, 2)
        self.assertEqual(batch.failed_rows, 0)
        self.assertEqual(AttendanceInput.objects.count(), 2)

        att1 = AttendanceInput.objects.get(employee=self.emp1)
        self.assertEqual(att1.paid_days, Decimal("25"))
        self.assertEqual(att1.lop_days, Decimal("5"))

    def test_partial_import_with_invalid_rows(self):
        csv = (
            "employee_id,paid_days,lop_days,overtime_hours,"
            "shift_allowance_amount\n"
            "EMP001,25,5,0,0\n"
            "UNKNOWN,30,0,0,0\n"
        )
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_attendance_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.PARTIAL)
        self.assertEqual(batch.success_rows, 1)
        self.assertEqual(batch.failed_rows, 1)
        self.assertEqual(UploadRowError.objects.count(), 1)

    def test_completely_failed_import(self):
        csv = (
            "employee_id,paid_days,lop_days,overtime_hours,"
            "shift_allowance_amount\n"
            "BAD1,x,5,0,0\n"
            "BAD2,30,y,0,0\n"
        )
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_attendance_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.FAILED)
        self.assertEqual(batch.failed_rows, 2)

    def test_locked_period_fails_batch(self):
        self.period.status = PayPeriodStatus.LOCKED
        self.period.save()
        csv = "employee_id,paid_days,lop_days,overtime_hours,shift_allowance_amount\nEMP001,25,5,0,0\n"
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_attendance_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.FAILED)
        self.assertIn("locked", batch.notes.lower())

    def test_empty_csv_fails(self):
        csv = "employee_id,paid_days,lop_days,overtime_hours,shift_allowance_amount\n"
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_attendance_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.FAILED)
        self.assertEqual(batch.total_rows, 0)


class VariableInputCSVImportTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="VarImport Corp", subdomain="import-var"
        )
        self.user = User.objects.create_user(
            email="admin@varimport.com",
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

    def _csv_bytes(self, content: str) -> SimpleUploadedFile:
        return SimpleUploadedFile(
            "variable.csv",
            content.encode("utf-8"),
            content_type="text/csv",
        )

    def test_valid_variable_csv(self):
        csv = (
            "employee_id,component_code,amount,description\n"
            "EMP001,BONUS,5000,Annual bonus\n"
        )
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.VARIABLE_INPUT,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_variable_input_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.IMPORTED)
        self.assertEqual(batch.success_rows, 1)
        self.assertEqual(VariableInput.objects.count(), 1)

        vi = VariableInput.objects.first()
        self.assertEqual(vi.amount, Decimal("5000"))
        self.assertEqual(vi.description, "Annual bonus")

    def test_invalid_component_code(self):
        csv = (
            "employee_id,component_code,amount,description\n"
            "EMP001,NONEXIST,5000,\n"
        )
        batch = create_upload_batch(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.VARIABLE_INPUT,
            file=self._csv_bytes(csv),
            actor=self.user,
        )
        batch = process_variable_input_csv(
            batch=batch, actor=self.user,
        )
        self.assertEqual(batch.status, UploadStatus.FAILED)
        self.assertEqual(batch.failed_rows, 1)


class ErrorReportTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Err Corp", subdomain="err-report"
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

    def test_generate_error_report(self):
        batch = UploadBatch.objects.create(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
            status=UploadStatus.PARTIAL,
        )
        UploadRowError.objects.create(
            batch=batch,
            row_number=2,
            employee_code="BAD1",
            errors=["Unknown employee_id"],
        )
        csv_str = generate_error_report_csv(batch)
        self.assertIsNotNone(csv_str)
        self.assertIn("BAD1", csv_str)
        self.assertIn("Unknown employee_id", csv_str)
        batch.refresh_from_db()
        self.assertTrue(batch.error_report.name)

    def test_no_errors_returns_none(self):
        batch = UploadBatch.objects.create(
            company=self.company,
            pay_period=self.period,
            upload_type=UploadType.ATTENDANCE,
        )
        result = generate_error_report_csv(batch)
        self.assertIsNone(result)
