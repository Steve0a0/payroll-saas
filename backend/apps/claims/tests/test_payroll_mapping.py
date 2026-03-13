"""
Payroll mapping tests for Claims.

Covers:
- assign_pay_period (happy path, locked period error)
- map_claim_to_variable_input (happy path, missing period, missing component)
- mark_claim_paid
"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company
from apps.compensation.models import SalaryComponent
from apps.employees.models import Employee
from apps.payroll.models import (
    PayPeriod,
    PayPeriodStatus,
    PayrollCalendar,
    VariableInput,
)

from ..models import ClaimStatus, ClaimType
from ..services import (
    ClaimTransitionError,
    PayPeriodNotOpenError,
    approve_claim,
    assign_pay_period,
    create_claim_draft,
    map_claim_to_variable_input,
    mark_claim_paid,
    submit_claim,
)


class _PayrollMappingBase(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="PayMap Corp", subdomain="paymap", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.admin = User.objects.create_user(
            email="admin@paymap.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.emp_user = User.objects.create_user(
            email="emp@paymap.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
        )
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.emp_user,
            employee_id="EMP001",
            first_name="Dana",
            last_name="Reyes",
            date_of_joining=date(2024, 1, 1),
        )

        # Salary component for payout mapping
        self.component = SalaryComponent.objects.create(
            company=self.company,
            code="REIMB_TRAVEL",
            name="Travel Reimbursement",
            category=SalaryComponent.Category.REIMBURSEMENT,
        )

        self.claim_type = ClaimType.objects.create(
            company=self.company,
            code="TRAVEL",
            name="Travel",
            requires_receipt=False,
            payout_component=self.component,
        )
        self.claim_type_no_comp = ClaimType.objects.create(
            company=self.company,
            code="MISC",
            name="Miscellaneous",
            requires_receipt=False,
        )

        self.calendar = PayrollCalendar.objects.create(
            company=self.company, name="Monthly", code="MON",
        )
        self.period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.calendar,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=6,
            period_start=date(2025, 6, 1),
            period_end=date(2025, 6, 30),
            calendar_days=30,
            status=PayPeriodStatus.OPEN,
        )
        self.locked_period = PayPeriod.objects.create(
            company=self.company,
            calendar=self.calendar,
            financial_year_label="2025-2026",
            fy_start_year=2025,
            month=5,
            period_start=date(2025, 5, 1),
            period_end=date(2025, 5, 31),
            calendar_days=31,
            status=PayPeriodStatus.LOCKED,
        )

    def _create_approved_claim(self, claim_type=None, pay_period=None):
        ct = claim_type or self.claim_type
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": ct,
                "claim_date": date(2025, 6, 1),
                "title": "Test mapping",
                "claimed_amount": Decimal("5000.00"),
            },
            actor=self.emp_user,
        )
        submit_claim(instance=claim, actor=self.emp_user)
        return approve_claim(
            instance=claim,
            approved_amount=Decimal("5000.00"),
            actor=self.admin,
            pay_period=pay_period,
        )


class AssignPayPeriodTest(_PayrollMappingBase):
    def test_assign_open_period(self):
        claim = self._create_approved_claim()
        updated = assign_pay_period(
            instance=claim, pay_period=self.period, actor=self.admin,
        )
        self.assertEqual(updated.pay_period, self.period)

    def test_assign_locked_period_fails(self):
        claim = self._create_approved_claim()
        with self.assertRaises(PayPeriodNotOpenError):
            assign_pay_period(
                instance=claim, pay_period=self.locked_period, actor=self.admin,
            )

    def test_assign_to_non_approved_fails(self):
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "Draft claim",
                "claimed_amount": Decimal("100.00"),
            },
            actor=self.emp_user,
        )
        with self.assertRaises(ClaimTransitionError):
            assign_pay_period(
                instance=claim, pay_period=self.period, actor=self.admin,
            )


class MapToPayrollTest(_PayrollMappingBase):
    def test_map_creates_variable_input(self):
        claim = self._create_approved_claim(pay_period=self.period)
        updated = map_claim_to_variable_input(
            instance=claim, actor=self.admin,
        )
        self.assertIsNotNone(updated.variable_input)
        vi = VariableInput.objects.get(pk=updated.variable_input.pk)
        self.assertEqual(vi.amount, Decimal("5000.00"))
        self.assertEqual(vi.component, self.component)
        self.assertEqual(vi.employee, self.employee)

    def test_map_without_period_fails(self):
        claim = self._create_approved_claim()  # no pay_period
        with self.assertRaises(ValidationError):
            map_claim_to_variable_input(instance=claim, actor=self.admin)

    def test_map_without_component_fails(self):
        claim = self._create_approved_claim(
            claim_type=self.claim_type_no_comp, pay_period=self.period,
        )
        with self.assertRaises(ValidationError):
            map_claim_to_variable_input(instance=claim, actor=self.admin)


class MarkPaidTest(_PayrollMappingBase):
    def test_mark_paid(self):
        claim = self._create_approved_claim()
        paid = mark_claim_paid(instance=claim, actor=self.admin)
        self.assertEqual(paid.status, ClaimStatus.PAID)
        self.assertIsNotNone(paid.paid_at)

    def test_mark_paid_from_draft_fails(self):
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "Draft",
                "claimed_amount": Decimal("100.00"),
            },
            actor=self.emp_user,
        )
        with self.assertRaises(ClaimTransitionError):
            mark_claim_paid(instance=claim, actor=self.admin)
