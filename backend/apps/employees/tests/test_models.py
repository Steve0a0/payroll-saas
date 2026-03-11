"""
Comprehensive model tests for the employees app.

Covers:
- Department: create, unique code per company, same code cross-company, parent/child
- Designation: create, unique code
- Grade: create, unique code
- Location: create, unique code, __str__
- Employee: create, full_name, unique id per company, cross-company id, is_active_employee
           for every status, clean() validations (exit before joining, terminated requires
           exit, confirmation before joining)
- BankDetail: primary enforcement, masked display
- StatutoryDetail: create, one-to-one enforcement
"""
from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.companies.models import Company

from ..models import (
    Department,
    Designation,
    Employee,
    EmployeeBankDetail,
    EmployeeStatutoryDetail,
    Grade,
    Location,
)


# ---------------------------------------------------------------------------
# Department
# ---------------------------------------------------------------------------
class DepartmentModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-dm")

    def test_create_department(self):
        dept = Department.objects.create(company=self.company, name="Engineering", code="ENG")
        self.assertEqual(str(dept), f"Engineering ({self.company.pk})")
        self.assertTrue(dept.is_active)

    def test_unique_code_per_company(self):
        Department.objects.create(company=self.company, name="HR", code="HR")
        with self.assertRaises(Exception):
            Department.objects.create(company=self.company, name="HR2", code="HR")

    def test_same_code_different_company(self):
        other = Company.objects.create(name="Other Corp", subdomain="othercorp-dm")
        Department.objects.create(company=self.company, name="HR", code="HR")
        dept2 = Department.objects.create(company=other, name="HR", code="HR")
        self.assertEqual(dept2.code, "HR")

    def test_parent_child_relationship(self):
        parent = Department.objects.create(company=self.company, name="Tech", code="TECH")
        child = Department.objects.create(company=self.company, name="Backend", code="BE", parent=parent)
        self.assertEqual(child.parent, parent)
        self.assertIn(child, parent.children.all())


# ---------------------------------------------------------------------------
# Designation
# ---------------------------------------------------------------------------
class DesignationModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-desig")

    def test_create_designation(self):
        d = Designation.objects.create(company=self.company, name="SE", code="SE", level=3)
        self.assertEqual(str(d), "SE")
        self.assertEqual(d.level, 3)

    def test_unique_code_per_company(self):
        Designation.objects.create(company=self.company, name="SE", code="SE")
        with self.assertRaises(Exception):
            Designation.objects.create(company=self.company, name="SE2", code="SE")


# ---------------------------------------------------------------------------
# Grade
# ---------------------------------------------------------------------------
class GradeModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-grade")

    def test_create_grade(self):
        g = Grade.objects.create(company=self.company, name="G5", code="G5", rank=5)
        self.assertEqual(str(g), "G5")
        self.assertEqual(g.rank, 5)

    def test_unique_code_per_company(self):
        Grade.objects.create(company=self.company, name="G5", code="G5")
        with self.assertRaises(Exception):
            Grade.objects.create(company=self.company, name="G5b", code="G5")


# ---------------------------------------------------------------------------
# Location
# ---------------------------------------------------------------------------
class LocationModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-loc")

    def test_create_location(self):
        loc = Location.objects.create(
            company=self.company, name="Mumbai HQ", code="MUM",
            city="Mumbai", state="Maharashtra",
        )
        self.assertEqual(str(loc), "Mumbai HQ – Mumbai")

    def test_unique_code_per_company(self):
        Location.objects.create(company=self.company, name="HQ", code="HQ")
        with self.assertRaises(Exception):
            Location.objects.create(company=self.company, name="HQ2", code="HQ")


# ---------------------------------------------------------------------------
# Employee
# ---------------------------------------------------------------------------
class EmployeeModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-emp")
        self.dept = Department.objects.create(company=self.company, name="Eng", code="ENG")

    def test_create_employee(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
            department=self.dept, date_of_joining=date(2024, 1, 15),
            status=Employee.Status.ACTIVE,
        )
        self.assertEqual(emp.full_name, "John Doe")
        self.assertTrue(emp.is_active_employee)
        self.assertEqual(str(emp), "EMP001 – John Doe")

    def test_full_name_with_middle_name(self):
        emp = Employee.objects.create(
            company=self.company, employee_id="EMP002",
            first_name="John", middle_name="Michael", last_name="Doe",
        )
        self.assertEqual(emp.full_name, "John Michael Doe")

    def test_unique_employee_id_per_company(self):
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="A", last_name="B",
        )
        with self.assertRaises(Exception):
            Employee.objects.create(
                company=self.company, employee_id="EMP001",
                first_name="C", last_name="D",
            )

    def test_same_employee_id_different_company(self):
        other = Company.objects.create(name="Other Corp", subdomain="othercorp-emp")
        Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="A", last_name="B",
        )
        emp2 = Employee.objects.create(
            company=other, employee_id="EMP001",
            first_name="C", last_name="D",
        )
        self.assertEqual(emp2.employee_id, "EMP001")

    def test_is_active_employee_states(self):
        active_states = [Employee.Status.ACTIVE, Employee.Status.ON_LEAVE, Employee.Status.ON_NOTICE]
        inactive_states = [
            Employee.Status.DRAFT, Employee.Status.SUSPENDED,
            Employee.Status.TERMINATED, Employee.Status.RETIRED,
        ]
        for i, st in enumerate(active_states):
            emp = Employee.objects.create(
                company=self.company, employee_id=f"ACT{i}",
                first_name="A", last_name="B", status=st,
            )
            self.assertTrue(emp.is_active_employee, f"Status {st} should be active")

        for i, st in enumerate(inactive_states):
            emp = Employee.objects.create(
                company=self.company, employee_id=f"INACT{i}",
                first_name="A", last_name="B", status=st,
            )
            self.assertFalse(emp.is_active_employee, f"Status {st} should be inactive")

    def test_clean_exit_before_joining(self):
        emp = Employee(
            company=self.company, employee_id="EMP_V",
            first_name="A", last_name="B",
            date_of_joining=date(2024, 6, 1),
            date_of_exit=date(2024, 1, 1),
        )
        with self.assertRaises(ValidationError) as ctx:
            emp.clean()
        self.assertIn("date_of_exit", ctx.exception.message_dict)

    def test_clean_terminated_requires_exit_date(self):
        emp = Employee(
            company=self.company, employee_id="EMP_T",
            first_name="A", last_name="B",
            status=Employee.Status.TERMINATED,
        )
        with self.assertRaises(ValidationError) as ctx:
            emp.clean()
        self.assertIn("date_of_exit", ctx.exception.message_dict)

    def test_clean_confirmation_before_joining(self):
        emp = Employee(
            company=self.company, employee_id="EMP_C",
            first_name="A", last_name="B",
            date_of_joining=date(2024, 6, 1),
            date_of_confirmation=date(2024, 3, 1),
        )
        with self.assertRaises(ValidationError) as ctx:
            emp.clean()
        self.assertIn("date_of_confirmation", ctx.exception.message_dict)

    def test_clean_valid_dates(self):
        """No error when dates are consistent."""
        emp = Employee(
            company=self.company, employee_id="EMP_OK",
            first_name="A", last_name="B",
            date_of_joining=date(2024, 1, 1),
            date_of_confirmation=date(2024, 7, 1),
            date_of_exit=date(2025, 1, 1),
            status=Employee.Status.TERMINATED,
        )
        emp.clean()


# ---------------------------------------------------------------------------
# Bank Details
# ---------------------------------------------------------------------------
class BankDetailTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-bk2")
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="A", last_name="B",
        )

    def test_primary_uniqueness(self):
        b1 = EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="HDFC", account_number="1234567890", is_primary=True,
        )
        b2 = EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="SBI", account_number="9876543210", is_primary=True,
        )
        b1.refresh_from_db()
        self.assertFalse(b1.is_primary)
        self.assertTrue(b2.is_primary)

    def test_masked_display(self):
        b = EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="HDFC", account_number="1234567890",
        )
        self.assertEqual(str(b), "HDFC – 7890")

    def test_multiple_bank_accounts(self):
        b1 = EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="HDFC", account_number="1111", is_primary=True,
        )
        b2 = EmployeeBankDetail.objects.create(
            employee=self.emp, bank_name="SBI", account_number="2222", is_primary=False,
        )
        self.assertEqual(self.emp.bank_details.count(), 2)


# ---------------------------------------------------------------------------
# Statutory Details
# ---------------------------------------------------------------------------
class StatutoryDetailTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-stat2")
        self.emp = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="A", last_name="B",
        )

    def test_create_statutory(self):
        stat = EmployeeStatutoryDetail.objects.create(
            employee=self.emp,
            pan="ABCDE1234F",
            aadhaar="123456789012",
            uan="123456789012",
        )
        self.assertEqual(str(stat), "Statutory – EMP001 – A B")

    def test_one_to_one_enforced(self):
        EmployeeStatutoryDetail.objects.create(employee=self.emp, pan="ABCDE1234F")
        with self.assertRaises(Exception):
            EmployeeStatutoryDetail.objects.create(employee=self.emp, pan="XYZAB9876G")
