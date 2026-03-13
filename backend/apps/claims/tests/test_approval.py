"""
Claim approval workflow tests.

Covers:
- approve_claim (with / without pay period)
- reject_claim
- Invalid transitions
- Approved amount validation
"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company
from apps.employees.models import Employee
from apps.payroll.models import PayPeriod, PayPeriodStatus, PayrollCalendar

from ..models import ClaimActionLog, ClaimStatus, ClaimType
from ..services import (
    ClaimTransitionError,
    approve_claim,
    create_claim_draft,
    reject_claim,
    submit_claim,
)


class _ApprovalBase(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Approve Corp", subdomain="approvecorp", status="active",
        )
        self.role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.admin = User.objects.create_user(
            email="admin@approvecorp.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
            role=self.role,
        )
        self.emp_user = User.objects.create_user(
            email="emp@approvecorp.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
        )
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.emp_user,
            employee_id="EMP001",
            first_name="Charlie",
            last_name="Brown",
            date_of_joining=date(2024, 1, 1),
        )
        self.claim_type = ClaimType.objects.create(
            company=self.company,
            code="MEDICAL",
            name="Medical",
            requires_receipt=False,
        )
        # Create a submitted claim
        self.claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "Doctor visit",
                "claimed_amount": Decimal("3000.00"),
            },
            actor=self.emp_user,
        )
        submit_claim(instance=self.claim, actor=self.emp_user)

        # Pay period for optional mapping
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


class ApproveClaimTest(_ApprovalBase):
    def test_approve_basic(self):
        approved = approve_claim(
            instance=self.claim,
            approved_amount=Decimal("3000.00"),
            actor=self.admin,
        )
        self.assertEqual(approved.status, ClaimStatus.APPROVED)
        self.assertEqual(approved.approved_amount, Decimal("3000.00"))
        self.assertIsNotNone(approved.reviewed_at)
        self.assertEqual(approved.reviewed_by, self.admin)

    def test_approve_partial_amount(self):
        approved = approve_claim(
            instance=self.claim,
            approved_amount=Decimal("2000.00"),
            actor=self.admin,
            notes="Partial approval",
        )
        self.assertEqual(approved.approved_amount, Decimal("2000.00"))
        self.assertEqual(approved.approval_notes, "Partial approval")

    def test_approve_amount_exceeds_claimed_fails(self):
        with self.assertRaises(ValidationError):
            approve_claim(
                instance=self.claim,
                approved_amount=Decimal("5000.00"),
                actor=self.admin,
            )

    def test_approve_zero_amount_fails(self):
        with self.assertRaises(ValidationError):
            approve_claim(
                instance=self.claim,
                approved_amount=Decimal("0"),
                actor=self.admin,
            )

    def test_approve_with_pay_period(self):
        approved = approve_claim(
            instance=self.claim,
            approved_amount=Decimal("3000.00"),
            actor=self.admin,
            pay_period=self.period,
        )
        self.assertEqual(approved.pay_period, self.period)

    def test_approve_from_draft_fails(self):
        draft = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "Still draft",
                "claimed_amount": Decimal("100.00"),
            },
            actor=self.emp_user,
        )
        with self.assertRaises(ClaimTransitionError):
            approve_claim(
                instance=draft,
                approved_amount=Decimal("100.00"),
                actor=self.admin,
            )

    def test_action_log_created_on_approve(self):
        approve_claim(
            instance=self.claim,
            approved_amount=Decimal("3000.00"),
            actor=self.admin,
        )
        self.assertTrue(
            ClaimActionLog.objects.filter(
                claim=self.claim, action="approved",
            ).exists()
        )


class RejectClaimTest(_ApprovalBase):
    def test_reject_submitted(self):
        rejected = reject_claim(
            instance=self.claim,
            reason="Insufficient documentation",
            actor=self.admin,
        )
        self.assertEqual(rejected.status, ClaimStatus.REJECTED)
        self.assertEqual(rejected.rejection_reason, "Insufficient documentation")
        self.assertIsNotNone(rejected.reviewed_at)

    def test_reject_from_under_review(self):
        self.claim.status = ClaimStatus.UNDER_REVIEW
        self.claim.save()
        rejected = reject_claim(
            instance=self.claim,
            reason="Policy violation",
            actor=self.admin,
        )
        self.assertEqual(rejected.status, ClaimStatus.REJECTED)

    def test_reject_from_draft_fails(self):
        draft = create_claim_draft(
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
            reject_claim(
                instance=draft,
                reason="Not allowed",
                actor=self.admin,
            )

    def test_reject_already_approved_fails(self):
        approve_claim(
            instance=self.claim,
            approved_amount=Decimal("3000.00"),
            actor=self.admin,
        )
        with self.assertRaises(ClaimTransitionError):
            reject_claim(
                instance=self.claim,
                reason="Too late",
                actor=self.admin,
            )
