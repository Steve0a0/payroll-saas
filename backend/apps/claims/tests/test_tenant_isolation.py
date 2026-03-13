"""
Tenant isolation tests for the Claims app.

Ensures that claims, claim types, and attachments are strictly scoped
to the owning company via CompanyScopedMixin.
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


class TenantIsolationTest(TestCase):
    def setUp(self):
        self.admin_role, _ = Role.objects.get_or_create(
            code="company_admin",
            defaults={"name": "Company Admin", "scope": "company", "is_system_role": True},
        )
        # Company A
        self.co_a = Company.objects.create(
            name="Tenant A", subdomain="tenanta", status="active",
        )
        self.admin_a = User.objects.create_user(
            email="admin@tenanta.com",
            password="TestPass123!",
            company=self.co_a,
            user_scope="company",
            status="active",
            role=self.admin_role,
        )
        self.emp_a = Employee.objects.create(
            company=self.co_a,
            user=self.admin_a,
            employee_id="A001",
            first_name="Admin",
            last_name="A",
            date_of_joining=date(2024, 1, 1),
        )
        self.ct_a = ClaimType.objects.create(
            company=self.co_a, code="TRAVEL_A", name="Travel A",
        )
        self.claim_a = Claim.objects.create(
            company=self.co_a,
            employee=self.emp_a,
            claim_type=self.ct_a,
            claim_date=date(2025, 6, 1),
            title="A Corp Claim",
            claimed_amount=Decimal("500.00"),
            status=ClaimStatus.DRAFT,
        )

        # Company B
        self.co_b = Company.objects.create(
            name="Tenant B", subdomain="tenantb", status="active",
        )
        self.admin_b = User.objects.create_user(
            email="admin@tenantb.com",
            password="TestPass123!",
            company=self.co_b,
            user_scope="company",
            status="active",
            role=self.admin_role,
        )
        self.emp_b = Employee.objects.create(
            company=self.co_b,
            user=self.admin_b,
            employee_id="B001",
            first_name="Admin",
            last_name="B",
            date_of_joining=date(2024, 1, 1),
        )

        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.admin_a)
        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.admin_b)

    # ---- Claim Types ----

    def test_claim_types_isolated(self):
        # B sees no types (A's type is invisible)
        resp = self.client_b.get(TYPES_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 0)

    def test_claim_type_detail_cross_tenant_404(self):
        resp = self.client_b.get(f"{TYPES_URL}{self.ct_a.pk}/")
        self.assertEqual(resp.status_code, 404)

    # ---- Claims ----

    def test_claims_isolated(self):
        resp = self.client_b.get(CLAIMS_URL)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 0)

    def test_claim_detail_cross_tenant_404(self):
        resp = self.client_b.get(f"{CLAIMS_URL}{self.claim_a.pk}/")
        self.assertEqual(resp.status_code, 404)

    def test_submit_cross_tenant_claim_404(self):
        resp = self.client_b.post(
            f"{CLAIMS_URL}{self.claim_a.pk}/submit/",
        )
        self.assertEqual(resp.status_code, 404)
