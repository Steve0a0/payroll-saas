"""
Tests for payroll validators.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.core.exceptions import ValidationError as DjangoValidationError

from ..validators import (
    validate_attendance_row,
    validate_upload_file,
    validate_variable_input_row,
)


class UploadFileValidatorTest(TestCase):
    def test_valid_csv(self):
        f = SimpleUploadedFile("data.csv", b"a,b,c", content_type="text/csv")
        validate_upload_file(f)  # should not raise

    def test_invalid_extension(self):
        f = SimpleUploadedFile(
            "data.xlsx", b"a,b,c", content_type="application/octet-stream"
        )
        with self.assertRaises(DjangoValidationError):
            validate_upload_file(f)

    def test_file_too_large(self):
        content = b"x" * (10 * 1024 * 1024 + 1)  # 10 MB + 1
        f = SimpleUploadedFile("data.csv", content, content_type="text/csv")
        with self.assertRaises(DjangoValidationError):
            validate_upload_file(f)


class AttendanceRowValidatorTest(TestCase):
    def test_valid_row(self):
        row = {
            "employee_id": "EMP001",
            "paid_days": "25",
            "lop_days": "5",
            "overtime_hours": "10",
            "shift_allowance_amount": "500",
        }
        errors = validate_attendance_row(
            row, row_number=2, company_employee_ids={"EMP001"}, calendar_days=30,
        )
        self.assertEqual(errors, [])

    def test_unknown_employee(self):
        row = {
            "employee_id": "UNKNOWN",
            "paid_days": "25",
            "lop_days": "5",
            "overtime_hours": "0",
            "shift_allowance_amount": "0",
        }
        errors = validate_attendance_row(
            row, row_number=2, company_employee_ids={"EMP001"}, calendar_days=30,
        )
        self.assertTrue(len(errors) > 0)
        self.assertTrue(any("employee" in e.lower() for e in errors))

    def test_negative_paid_days(self):
        row = {
            "employee_id": "EMP001",
            "paid_days": "-1",
            "lop_days": "0",
            "overtime_hours": "0",
            "shift_allowance_amount": "0",
        }
        errors = validate_attendance_row(
            row, row_number=2, company_employee_ids={"EMP001"}, calendar_days=30,
        )
        self.assertTrue(len(errors) > 0)

    def test_missing_employee_id(self):
        row = {
            "employee_id": "",
            "paid_days": "25",
            "lop_days": "5",
            "overtime_hours": "0",
            "shift_allowance_amount": "0",
        }
        errors = validate_attendance_row(
            row, row_number=2, company_employee_ids={"EMP001"}, calendar_days=30,
        )
        self.assertTrue(len(errors) > 0)

    def test_days_exceed_calendar(self):
        row = {
            "employee_id": "EMP001",
            "paid_days": "25",
            "lop_days": "10",
            "overtime_hours": "0",
            "shift_allowance_amount": "0",
        }
        # 25+10 = 35 > 30 calendar days
        errors = validate_attendance_row(
            row, row_number=2, company_employee_ids={"EMP001"}, calendar_days=30,
        )
        self.assertTrue(len(errors) > 0)


class VariableInputRowValidatorTest(TestCase):
    def test_valid_row(self):
        row = {
            "employee_id": "EMP001",
            "component_code": "BONUS",
            "amount": "5000",
        }
        errors = validate_variable_input_row(
            row,
            row_number=2,
            company_employee_ids={"EMP001"},
            company_component_codes={"BONUS"},
        )
        self.assertEqual(errors, [])

    def test_unknown_component(self):
        row = {
            "employee_id": "EMP001",
            "component_code": "NONEXIST",
            "amount": "5000",
        }
        errors = validate_variable_input_row(
            row,
            row_number=2,
            company_employee_ids={"EMP001"},
            company_component_codes={"BONUS"},
        )
        self.assertTrue(len(errors) > 0)

    def test_negative_amount(self):
        row = {
            "employee_id": "EMP001",
            "component_code": "BONUS",
            "amount": "-100",
        }
        errors = validate_variable_input_row(
            row,
            row_number=2,
            company_employee_ids={"EMP001"},
            company_component_codes={"BONUS"},
        )
        self.assertTrue(len(errors) > 0)
