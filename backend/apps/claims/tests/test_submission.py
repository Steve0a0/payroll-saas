"""
Claim submission workflow tests.

Covers:
- create_claim_draft
- update_claim_draft
- submit_claim (including receipt-required validation)
- cancel_claim from various statuses
"""
from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import Claim, ClaimActionLog, ClaimStatus, ClaimType
from ..services import (
    ClaimTransitionError,
    cancel_claim,
    create_claim_draft,
    submit_claim,
    update_claim_draft,
)


class _SubmissionBase(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Sub Corp", subdomain="subcorp", status="active",
        )
        self.user = User.objects.create_user(
            email="emp@subcorp.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
        )
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.user,
            employee_id="EMP001",
            first_name="Bob",
            last_name="Smith",
            date_of_joining=date(2024, 1, 1),
        )
        self.claim_type = ClaimType.objects.create(
            company=self.company,
            code="MEAL",
            name="Meal Allowance",
            max_amount_per_claim=Decimal("5000.00"),
            requires_receipt=True,
        )
        self.claim_type_no_receipt = ClaimType.objects.create(
            company=self.company,
            code="FUEL",
            name="Fuel Allowance",
            requires_receipt=False,
        )


class CreateDraftTest(_SubmissionBase):
    def test_create_successful(self):
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "Team lunch",
                "claimed_amount": Decimal("1500.00"),
            },
            actor=self.user,
        )
        self.assertEqual(claim.status, ClaimStatus.DRAFT)
        self.assertEqual(claim.claimed_amount, Decimal("1500.00"))
        self.assertEqual(claim.employee, self.employee)
        # Should have an action log entry
        self.assertTrue(
            ClaimActionLog.objects.filter(claim=claim, action="created").exists()
        )

    def test_create_exceeds_per_claim_limit(self):
        with self.assertRaises(ValidationError):
            create_claim_draft(
                company=self.company,
                employee=self.employee,
                data={
                    "claim_type": self.claim_type,
                    "claim_date": date(2025, 6, 1),
                    "title": "Too expensive",
                    "claimed_amount": Decimal("60000.00"),
                },
                actor=self.user,
            )

    def test_create_with_zero_amount(self):
        with self.assertRaises(ValidationError):
            create_claim_draft(
                company=self.company,
                employee=self.employee,
                data={
                    "claim_type": self.claim_type,
                    "claim_date": date(2025, 6, 1),
                    "title": "Zero claim",
                    "claimed_amount": Decimal("0"),
                },
                actor=self.user,
            )

    def test_create_with_inactive_type_fails(self):
        self.claim_type.is_active = False
        self.claim_type.save()
        with self.assertRaises(ValidationError):
            create_claim_draft(
                company=self.company,
                employee=self.employee,
                data={
                    "claim_type": self.claim_type,
                    "claim_date": date(2025, 6, 1),
                    "title": "Inactive type",
                    "claimed_amount": Decimal("100.00"),
                },
                actor=self.user,
            )


class UpdateDraftTest(_SubmissionBase):
    def setUp(self):
        super().setUp()
        self.claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "Original",
                "claimed_amount": Decimal("1000.00"),
            },
            actor=self.user,
        )

    def test_update_draft_fields(self):
        updated = update_claim_draft(
            instance=self.claim,
            data={"title": "Updated Title", "claimed_amount": Decimal("2000.00")},
            actor=self.user,
        )
        self.assertEqual(updated.title, "Updated Title")
        self.assertEqual(updated.claimed_amount, Decimal("2000.00"))

    def test_update_non_draft_fails(self):
        self.claim.status = ClaimStatus.SUBMITTED
        self.claim.save()
        with self.assertRaises(ClaimTransitionError):
            update_claim_draft(
                instance=self.claim,
                data={"title": "Nope"},
                actor=self.user,
            )


class SubmitClaimTest(_SubmissionBase):
    def test_submit_without_receipt_fails(self):
        """receipt-required claim type needs at least one attachment."""
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type,
                "claim_date": date(2025, 6, 1),
                "title": "No receipt",
                "claimed_amount": Decimal("500.00"),
            },
            actor=self.user,
        )
        with self.assertRaises(ValidationError):
            submit_claim(instance=claim, actor=self.user)

    def test_submit_without_receipt_ok_when_not_required(self):
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type_no_receipt,
                "claim_date": date(2025, 6, 1),
                "title": "Fuel expense",
                "claimed_amount": Decimal("500.00"),
            },
            actor=self.user,
        )
        submitted = submit_claim(instance=claim, actor=self.user)
        self.assertEqual(submitted.status, ClaimStatus.SUBMITTED)
        self.assertIsNotNone(submitted.submitted_at)


class CancelClaimTest(_SubmissionBase):
    def test_cancel_draft(self):
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type_no_receipt,
                "claim_date": date(2025, 6, 1),
                "title": "To cancel",
                "claimed_amount": Decimal("100.00"),
            },
            actor=self.user,
        )
        cancelled = cancel_claim(instance=claim, actor=self.user)
        self.assertEqual(cancelled.status, ClaimStatus.CANCELLED)

    def test_cancel_submitted(self):
        claim = create_claim_draft(
            company=self.company,
            employee=self.employee,
            data={
                "claim_type": self.claim_type_no_receipt,
                "claim_date": date(2025, 6, 1),
                "title": "To cancel after submit",
                "claimed_amount": Decimal("100.00"),
            },
            actor=self.user,
        )
        submit_claim(instance=claim, actor=self.user)
        cancelled = cancel_claim(instance=claim, actor=self.user)
        self.assertEqual(cancelled.status, ClaimStatus.CANCELLED)

    def test_cancel_rejected_fails(self):
        claim = Claim.objects.create(
            company=self.company,
            employee=self.employee,
            claim_type=self.claim_type,
            claim_date=date(2025, 6, 1),
            title="Rejected",
            claimed_amount=Decimal("100.00"),
            status=ClaimStatus.REJECTED,
        )
        with self.assertRaises(ClaimTransitionError):
            cancel_claim(instance=claim, actor=self.user)
