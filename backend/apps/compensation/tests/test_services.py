"""
Service-layer tests for the compensation app.

Covers:
- assign_salary_structure: auto-close, overlap detection
- close_salary_assignment: sets effective_to + is_active
- get_current_assignment: with as_of date, past dates
- get_assignment_history: ordering
- compute_salary_breakdown: edge cases
"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)
from ..services import (
    assign_salary_structure,
    close_salary_assignment,
    compute_salary_breakdown,
    get_assignment_history,
    get_current_assignment,
)


class AssignSalaryStructureServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="comp-svc-assign")
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )

    def test_first_assignment(self):
        a = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
        )
        self.assertTrue(a.is_active)
        self.assertIsNone(a.effective_to)

    def test_auto_close_previous(self):
        a1 = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
        )
        a2 = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 7, 1),
        )
        a1.refresh_from_db()
        self.assertEqual(a1.effective_to, date(2024, 7, 1))
        self.assertIsNone(a2.effective_to)

    def test_overlap_with_closed_range_raises(self):
        """Create a closed-range assignment, then try to assign overlapping."""
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
            effective_to=date(2024, 12, 31),
            is_active=True,
        )
        with self.assertRaises(ValidationError):
            assign_salary_structure(
                employee=self.employee,
                structure=self.structure,
                annual_ctc=Decimal("1200000"),
                effective_from=date(2024, 6, 1),
                effective_to=date(2025, 6, 1),
            )

    def test_non_overlapping_closed_ranges_ok(self):
        """Two non-overlapping closed ranges should work fine."""
        EmployeeSalaryAssignment.objects.create(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
            effective_to=date(2024, 6, 30),
            is_active=True,
        )
        a2 = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 7, 1),
            effective_to=date(2024, 12, 31),
        )
        self.assertEqual(a2.effective_from, date(2024, 7, 1))


class CloseSalaryAssignmentServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="comp-svc-close")
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        self.assignment = EmployeeSalaryAssignment.objects.create(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 1, 1),
            is_active=True,
        )

    def test_close_sets_effective_to(self):
        closed = close_salary_assignment(
            assignment=self.assignment,
            effective_to=date(2024, 6, 30),
        )
        self.assertEqual(closed.effective_to, date(2024, 6, 30))
        self.assertFalse(closed.is_active)

    def test_close_persisted(self):
        close_salary_assignment(
            assignment=self.assignment,
            effective_to=date(2024, 6, 30),
        )
        self.assignment.refresh_from_db()
        self.assertFalse(self.assignment.is_active)


class GetAssignmentHistoryServiceTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="comp-svc-hist")
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Std", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )

    def test_history_ordered_by_effective_from_desc(self):
        a1 = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1), effective_to=date(2024, 6, 30),
            is_active=False,
        )
        a2 = EmployeeSalaryAssignment.objects.create(
            employee=self.employee, structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 7, 1),
            is_active=True,
        )
        history = list(get_assignment_history(self.employee))
        self.assertEqual(history[0].pk, a2.pk)
        self.assertEqual(history[1].pk, a1.pk)


class ComputeSalaryBreakdownEdgeCasesTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="comp-svc-brk")

    def test_structure_with_no_basic(self):
        """Structure without basic component — pct_basic lines should resolve to 0."""
        allowance = SalaryComponent.objects.create(
            company=self.company, name="Allowance", code="ALLOW",
            component_type="earning", category="special",
        )
        struct = SalaryStructure.objects.create(
            company=self.company, name="No Basic", code="NOBASIC",
        )
        SalaryStructureLine.objects.create(
            structure=struct, component=allowance,
            calc_type="pct_basic", value=Decimal("50"), sort_order=1,
        )
        result = compute_salary_breakdown(struct, Decimal("1200000"))
        comp = result["components"][0]
        self.assertEqual(comp["annual_amount"], "0.00")

    def test_employer_contribution_tracked(self):
        """Employer contribution type should be in totals."""
        epf = SalaryComponent.objects.create(
            company=self.company, name="Employer PF", code="EPF",
            component_type="employer_contribution", category="pf",
        )
        struct = SalaryStructure.objects.create(
            company=self.company, name="EPF Test", code="EPFTEST",
        )
        SalaryStructureLine.objects.create(
            structure=struct, component=epf,
            calc_type="flat", value=Decimal("21600"), sort_order=1,
        )
        result = compute_salary_breakdown(struct, Decimal("1200000"))
        self.assertEqual(result["totals"]["annual_employer_contributions"], "21600.00")


class PeriodGateTest(TestCase):
    """Verify that salary assignment is blocked when the covering pay period is locked/closed."""

    def setUp(self):
        self.company = Company.objects.create(name="Gate Corp", subdomain="gate-corp")
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP-GATE",
            first_name="Jane", last_name="Gate",
        )
        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Gated Struct", code="GATE",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )
        # Create a payroll calendar and generate FY 2025 periods
        from apps.payroll.models import PayrollCalendar
        from apps.payroll.services import generate_periods
        self.cal = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON", country_code="IN",
        )
        self.periods = generate_periods(self.cal, 2025)

    def test_assignment_allowed_when_period_open(self):
        """Assignment should succeed when covering period is OPEN."""
        a = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2025, 4, 15),  # April 2025 — OPEN
        )
        self.assertTrue(a.is_active)

    def test_assignment_blocked_when_period_locked(self):
        """Assignment should be rejected when covering period is LOCKED."""
        from apps.payroll.services import lock_period
        april = [p for p in self.periods if p.month == 4][0]
        lock_period(april)
        with self.assertRaises(ValidationError) as ctx:
            assign_salary_structure(
                employee=self.employee,
                structure=self.structure,
                annual_ctc=Decimal("1200000"),
                effective_from=date(2025, 4, 15),
            )
        self.assertIn("OPEN periods allow data changes", str(ctx.exception))

    def test_assignment_blocked_when_period_closed(self):
        """Assignment should be rejected when covering period is CLOSED."""
        from apps.payroll.services import close_period, lock_period
        april = [p for p in self.periods if p.month == 4][0]
        lock_period(april)
        close_period(april)
        with self.assertRaises(ValidationError) as ctx:
            assign_salary_structure(
                employee=self.employee,
                structure=self.structure,
                annual_ctc=Decimal("1200000"),
                effective_from=date(2025, 4, 15),
            )
        self.assertIn("OPEN periods allow data changes", str(ctx.exception))

    def test_assignment_allowed_when_no_period_exists(self):
        """If no pay period covers the date, assignment should proceed normally."""
        a = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2023, 1, 15),  # no period generated for 2023
        )
        self.assertTrue(a.is_active)
