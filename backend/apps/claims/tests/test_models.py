"""
Model-level tests for the Claims app.

Covers:
- ClaimType creation & unique constraint
- Claim creation, __str__, status helpers (can_submit / can_approve / can_reject / can_cancel)
- ClaimAttachment & ClaimActionLog creation
- CLAIM_TRANSITIONS correctness
"""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import (
    Claim,
    ClaimAction,
    ClaimActionLog,
    ClaimStatus,
    ClaimType,
    CLAIM_TRANSITIONS,
    Taxability,
)


class _ClaimsSetupMixin:
    """Shared helpers for creating prerequisite objects."""

    def _setup(self):
        self.company = Company.objects.create(
            name="Claims Corp", subdomain="claimscorp", status="active",
        )
        self.user = User.objects.create_user(
            email="emp@claimscorp.com",
            password="TestPass123!",
            company=self.company,
            user_scope="company",
            status="active",
        )
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.user,
            employee_id="EMP001",
            first_name="Alice",
            last_name="Johnson",
            date_of_joining=date(2024, 1, 15),
        )
        self.claim_type = ClaimType.objects.create(
            company=self.company,
            code="TRAVEL",
            name="Travel Expenses",
            taxability=Taxability.NON_TAXABLE,
            max_amount_per_claim=Decimal("50000.00"),
        )


class ClaimTypeModelTest(_ClaimsSetupMixin, TestCase):
    def setUp(self):
        self._setup()

    def test_create_claim_type(self):
        self.assertEqual(str(self.claim_type), "Travel Expenses (TRAVEL)")
        self.assertTrue(self.claim_type.is_active)
        self.assertEqual(self.claim_type.taxability, Taxability.NON_TAXABLE)

    def test_unique_code_per_company(self):
        with self.assertRaises(IntegrityError):
            ClaimType.objects.create(
                company=self.company, code="TRAVEL", name="Duplicate",
            )

    def test_same_code_different_company(self):
        other = Company.objects.create(
            name="Other", subdomain="otherco", status="active",
        )
        ct = ClaimType.objects.create(
            company=other, code="TRAVEL", name="Travel",
        )
        self.assertEqual(ct.code, "TRAVEL")


class ClaimModelTest(_ClaimsSetupMixin, TestCase):
    def setUp(self):
        self._setup()
        self.claim = Claim.objects.create(
            company=self.company,
            employee=self.employee,
            claim_type=self.claim_type,
            claim_date=date(2025, 6, 1),
            title="Flight to Mumbai",
            claimed_amount=Decimal("15000.00"),
            status=ClaimStatus.DRAFT,
        )

    def test_str(self):
        self.assertIn("Flight to Mumbai", str(self.claim))

    def test_is_editable_only_in_draft(self):
        self.assertTrue(self.claim.is_editable)
        self.claim.status = ClaimStatus.SUBMITTED
        self.assertFalse(self.claim.is_editable)

    def test_can_submit_from_draft(self):
        self.assertTrue(self.claim.can_submit())

    def test_can_approve_from_submitted(self):
        self.claim.status = ClaimStatus.SUBMITTED
        self.assertTrue(self.claim.can_approve())

    def test_cannot_approve_from_draft(self):
        self.assertFalse(self.claim.can_approve())

    def test_can_reject_from_submitted(self):
        self.claim.status = ClaimStatus.SUBMITTED
        self.assertTrue(self.claim.can_reject())

    def test_can_cancel_from_draft(self):
        self.assertTrue(self.claim.can_cancel())

    def test_cannot_cancel_from_rejected(self):
        self.claim.status = ClaimStatus.REJECTED
        self.assertFalse(self.claim.can_cancel())

    def test_cannot_cancel_from_paid(self):
        self.claim.status = ClaimStatus.PAID
        self.assertFalse(self.claim.can_cancel())


class ClaimTransitionsTest(TestCase):
    """Verify the transition map is complete and correct."""

    def test_all_statuses_present(self):
        for status in ClaimStatus.values:
            self.assertIn(status, CLAIM_TRANSITIONS)

    def test_terminal_states_have_no_transitions(self):
        for terminal in (ClaimStatus.REJECTED, ClaimStatus.PAID, ClaimStatus.CANCELLED):
            self.assertEqual(CLAIM_TRANSITIONS[terminal], set())

    def test_draft_transitions(self):
        self.assertEqual(
            CLAIM_TRANSITIONS[ClaimStatus.DRAFT],
            {ClaimStatus.SUBMITTED, ClaimStatus.CANCELLED},
        )

    def test_submitted_transitions(self):
        expected = {
            ClaimStatus.UNDER_REVIEW,
            ClaimStatus.APPROVED,
            ClaimStatus.REJECTED,
            ClaimStatus.CANCELLED,
        }
        self.assertEqual(CLAIM_TRANSITIONS[ClaimStatus.SUBMITTED], expected)

    def test_approved_transitions(self):
        self.assertEqual(
            CLAIM_TRANSITIONS[ClaimStatus.APPROVED],
            {ClaimStatus.PAID, ClaimStatus.CANCELLED},
        )


class ClaimActionLogTest(_ClaimsSetupMixin, TestCase):
    def setUp(self):
        self._setup()
        self.claim = Claim.objects.create(
            company=self.company,
            employee=self.employee,
            claim_type=self.claim_type,
            claim_date=date(2025, 6, 1),
            title="Test log",
            claimed_amount=Decimal("1000.00"),
        )

    def test_create_action_log(self):
        log = ClaimActionLog.objects.create(
            company=self.company,
            claim=self.claim,
            action=ClaimAction.CREATED,
            actor=self.user,
            to_status=ClaimStatus.DRAFT,
        )
        self.assertIn("created", str(log))
        self.assertEqual(log.action, ClaimAction.CREATED)
