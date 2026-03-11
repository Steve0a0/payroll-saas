"""
Comprehensive tests for compensation models.

Covers:
- SalaryComponent: create, unique code, __str__
- SalaryStructure: create, add lines, unique code
- SalaryStructureLine: unique_together violation
- SalaryBreakdown: full breakdown, flat amount, pct_basic, empty structure
- Assignment: create, auto-supersede, current assignment
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)


class SalaryComponentModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-comp")

    def test_create_component(self):
        comp = SalaryComponent.objects.create(
            company=self.company,
            name="Basic Pay",
            code="BASIC",
            component_type="earning",
            category="basic",
        )
        self.assertEqual(str(comp), "Basic Pay (BASIC)")

    def test_unique_code_per_company(self):
        SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC", component_type="earning",
        )
        with self.assertRaises(Exception):
            SalaryComponent.objects.create(
                company=self.company, name="Basic2", code="BASIC", component_type="earning",
            )

    def test_same_code_different_company(self):
        other = Company.objects.create(name="Other", subdomain="other-comp-comp")
        SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC", component_type="earning",
        )
        c2 = SalaryComponent.objects.create(
            company=other, name="Basic", code="BASIC", component_type="earning",
        )
        self.assertEqual(c2.code, "BASIC")

    def test_component_defaults(self):
        comp = SalaryComponent.objects.create(
            company=self.company, name="Bonus", code="BONUS", component_type="earning",
        )
        self.assertTrue(comp.is_active)
        self.assertEqual(comp.taxability, "taxable")
        self.assertTrue(comp.is_proratable)
        self.assertTrue(comp.is_gross_component)
        self.assertFalse(comp.is_pf_wage)
        self.assertFalse(comp.is_esic_wage)
        self.assertFalse(comp.is_pt_wage)


class SalaryStructureModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-struct")
        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic Pay", code="BASIC",
            component_type="earning", category="basic",
        )
        self.hra = SalaryComponent.objects.create(
            company=self.company, name="HRA", code="HRA",
            component_type="earning", category="hra",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Standard CTC", code="STD",
        )

    def test_add_lines(self):
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("40"),
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.hra,
            calc_type="pct_basic", value=Decimal("50"),
        )
        self.assertEqual(self.structure.lines.count(), 2)

    def test_unique_code_per_company(self):
        with self.assertRaises(Exception):
            SalaryStructure.objects.create(
                company=self.company, name="Standard2", code="STD",
            )

    def test_line_unique_together(self):
        """Cannot add the same component twice to one structure."""
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("40"),
        )
        with self.assertRaises(Exception):
            SalaryStructureLine.objects.create(
                structure=self.structure, component=self.basic,
                calc_type="pct_ctc", value=Decimal("60"),
            )


class SalaryBreakdownTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-bk")
        self.basic = SalaryComponent.objects.create(
            company=self.company, name="Basic Pay", code="BASIC",
            component_type="earning", category="basic",
        )
        self.hra = SalaryComponent.objects.create(
            company=self.company, name="HRA", code="HRA",
            component_type="earning", category="hra",
        )
        self.special = SalaryComponent.objects.create(
            company=self.company, name="Special Allowance", code="SA",
            component_type="earning", category="special",
        )
        self.pf_ded = SalaryComponent.objects.create(
            company=self.company, name="Employee PF", code="PF_EMP",
            component_type="deduction", category="pf",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Standard", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.basic,
            calc_type="pct_ctc", value=Decimal("40"), sort_order=1,
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.hra,
            calc_type="pct_basic", value=Decimal("50"), sort_order=2,
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.special,
            calc_type="pct_ctc", value=Decimal("48"), sort_order=3,
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=self.pf_ded,
            calc_type="pct_basic", value=Decimal("12"), sort_order=4,
        )

    def test_breakdown(self):
        from ..services import compute_salary_breakdown

        result = compute_salary_breakdown(
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
        )
        self.assertEqual(result["annual_ctc"], "1200000.00")
        self.assertEqual(result["monthly_ctc"], "100000.00")

        basic_comp = next(c for c in result["components"] if c["component_code"] == "BASIC")
        self.assertEqual(basic_comp["annual_amount"], "480000.00")

        hra_comp = next(c for c in result["components"] if c["component_code"] == "HRA")
        self.assertEqual(hra_comp["annual_amount"], "240000.00")

        pf_comp = next(c for c in result["components"] if c["component_code"] == "PF_EMP")
        self.assertEqual(pf_comp["annual_amount"], "57600.00")

    def test_breakdown_flat_amount(self):
        """Flat calc_type returns the line value directly."""
        from ..services import compute_salary_breakdown

        flat_comp = SalaryComponent.objects.create(
            company=self.company, name="Meal Voucher", code="MEAL",
            component_type="earning", category="special",
        )
        flat_struct = SalaryStructure.objects.create(
            company=self.company, name="Flat", code="FLAT",
        )
        SalaryStructureLine.objects.create(
            structure=flat_struct, component=flat_comp,
            calc_type="flat", value=Decimal("26400"), sort_order=1,
        )
        result = compute_salary_breakdown(flat_struct, Decimal("1200000"))
        comp = result["components"][0]
        self.assertEqual(comp["annual_amount"], "26400.00")

    def test_empty_structure(self):
        """Structure with no lines returns zero totals."""
        from ..services import compute_salary_breakdown

        empty_struct = SalaryStructure.objects.create(
            company=self.company, name="Empty", code="EMPTY",
        )
        result = compute_salary_breakdown(empty_struct, Decimal("1200000"))
        self.assertEqual(result["components"], [])
        self.assertEqual(result["totals"]["annual_earnings"], "0.00")


class AssignmentModelTest(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Test Corp", subdomain="testcorp-assign")
        self.employee = Employee.objects.create(
            company=self.company, employee_id="EMP001",
            first_name="John", last_name="Doe",
        )
        basic = SalaryComponent.objects.create(
            company=self.company, name="Basic", code="BASIC",
            component_type="earning", category="basic",
        )
        self.structure = SalaryStructure.objects.create(
            company=self.company, name="Standard", code="STD",
        )
        SalaryStructureLine.objects.create(
            structure=self.structure, component=basic,
            calc_type="pct_ctc", value=Decimal("100"), sort_order=1,
        )

    def test_assign_and_supersede(self):
        from ..services import assign_salary_structure, get_current_assignment

        a1 = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1000000"),
            effective_from=date(2024, 1, 1),
        )
        self.assertIsNone(a1.effective_to)

        a2 = assign_salary_structure(
            employee=self.employee,
            structure=self.structure,
            annual_ctc=Decimal("1200000"),
            effective_from=date(2024, 7, 1),
            reason="Promotion",
        )
        a1.refresh_from_db()
        self.assertEqual(a1.effective_to, date(2024, 7, 1))
        self.assertIsNone(a2.effective_to)

    def test_get_current_assignment_with_as_of(self):
        from ..services import assign_salary_structure, get_current_assignment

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
        # As of June 2024, a1 should still be the current one
        current = get_current_assignment(self.employee, as_of=date(2024, 6, 15))
        self.assertIsNotNone(current)
        self.assertEqual(current.annual_ctc, Decimal("1000000"))

        # As of August 2024, a2 should be current
        current = get_current_assignment(self.employee, as_of=date(2024, 8, 1))
        self.assertIsNotNone(current)
        self.assertEqual(current.annual_ctc, Decimal("1200000"))

    def test_no_current_assignment(self):
        from ..services import get_current_assignment

        current = get_current_assignment(self.employee, as_of=date(2020, 1, 1))
        self.assertIsNone(current)
