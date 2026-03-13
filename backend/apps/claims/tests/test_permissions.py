"""
API permission tests for the Claims app.

Covers:
- Employee can only see their own claims
- Approver (company_admin) sees all company claims
- Cross-company isolation at view level
- ClaimType write blocked for non-admin
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import Claim, ClaimStatus, ClaimType


CLAIMS_URL = "/api/v1/claims/"
TYPES_URL = "/api/v1/claim-types/"


class _PermBase(TestCase):
    """Shared setup for permission tests."""

    def setUp(self):
        # --- Company A ---
        self.company_a = Company.objects.create(
            name="A Corp", subdomain="acorp", status="active",
        )
        self.admin_role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        self.admin_a = User.objects.create_user(
            email="admin@acorp.com",
            password="TestPass123!",
            company=self.company_a,
            user_scope="company",
            status="active",
            role=self.admin_role,
        )
        self.emp1_user = User.objects.create_user(
            email="emp1@acorp.com",
            password="TestPass123!",
            company=self.company_a,
            user_scope="company",
            status="active",
        )
        self.emp2_user = User.objects.create_user(
            email="emp2@acorp.com",
            password="TestPass123!",
            company=self.company_a,
            user_scope="company",
            status="active",
        )
        self.emp1 = Employee.objects.create(
            company=self.company_a,
            user=self.emp1_user,
            employee_id="E001",
            first_name="Alice",
            last_name="A",
            date_of_joining=date(2024, 1, 1),
        )
        self.emp2 = Employee.objects.create(
            company=self.company_a,
            user=self.emp2_user,
            employee_id="E002",
            first_name="Bob",
            last_name="B",
            date_of_joining=date(2024, 1, 1),
        )
        self.ct_a = ClaimType.objects.create(
            company=self.company_a, code="TRAVEL", name="Travel",
        )

        # Create claims for both employees
        self.claim1 = Claim.objects.create(
            company=self.company_a,
            employee=self.emp1,
            claim_type=self.ct_a,
            claim_date=date(2025, 6, 1),
            title="Alice claim",
            claimed_amount=Decimal("1000.00"),
            status=ClaimStatus.DRAFT,
        )
        self.claim2 = Claim.objects.create(
            company=self.company_a,
            employee=self.emp2,
            claim_type=self.ct_a,
            claim_date=date(2025, 6, 1),
            title="Bob claim",
            claimed_amount=Decimal("2000.00"),
            status=ClaimStatus.DRAFT,
        )

        # --- Company B ---
        self.company_b = Company.objects.create(
            name="B Corp", subdomain="bcorp", status="active",
        )
        self.admin_b = User.objects.create_user(
            email="admin@bcorp.com",
            password="TestPass123!",
            company=self.company_b,
            user_scope="company",
            status="active",
            role=self.admin_role,
        )

        self.client = APIClient()


class EmployeeClaimVisibilityTest(_PermBase):
    """Employee should only see their own claims."""

    def test_emp1_sees_only_own_claims(self):
        self.client.force_authenticate(user=self.emp1_user)
        resp = self.client.get(CLAIMS_URL)
        self.assertEqual(resp.status_code, 200)
        ids = [c["id"] for c in resp.data["results"]]
        self.assertIn(str(self.claim1.pk), ids)
        self.assertNotIn(str(self.claim2.pk), ids)

    def test_emp2_sees_only_own_claims(self):
        self.client.force_authenticate(user=self.emp2_user)
        resp = self.client.get(CLAIMS_URL)
        self.assertEqual(resp.status_code, 200)
        ids = [c["id"] for c in resp.data["results"]]
        self.assertIn(str(self.claim2.pk), ids)
        self.assertNotIn(str(self.claim1.pk), ids)


class ApproverClaimVisibilityTest(_PermBase):
    """Admin / approver sees all company claims."""

    def test_admin_sees_all_company_claims(self):
        self.client.force_authenticate(user=self.admin_a)
        resp = self.client.get(CLAIMS_URL)
        self.assertEqual(resp.status_code, 200)
        ids = [c["id"] for c in resp.data["results"]]
        self.assertIn(str(self.claim1.pk), ids)
        self.assertIn(str(self.claim2.pk), ids)


class CrossCompanyIsolationTest(_PermBase):
    """Admin of Company B cannot see Company A claims."""

    def test_company_b_admin_no_company_a_claims(self):
        self.client.force_authenticate(user=self.admin_b)
        resp = self.client.get(CLAIMS_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 0)


class ClaimTypePermissionTest(_PermBase):
    """Non-admin employee cannot create claim types."""

    def test_employee_cannot_create_claim_type(self):
        self.client.force_authenticate(user=self.emp1_user)
        resp = self.client.post(
            TYPES_URL,
            {"code": "FOOD", "name": "Food Allowance"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_create_claim_type(self):
        self.client.force_authenticate(user=self.admin_a)
        resp = self.client.post(
            TYPES_URL,
            {"code": "FOOD", "name": "Food Allowance"},
            format="json",
        )
        self.assertIn(resp.status_code, (200, 201))

    def test_employee_can_list_claim_types(self):
        """All company members should be able to read claim types."""
        self.client.force_authenticate(user=self.emp1_user)
        resp = self.client.get(TYPES_URL)
        self.assertEqual(resp.status_code, 200)
