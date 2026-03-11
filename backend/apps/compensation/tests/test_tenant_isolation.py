"""
Tenant isolation tests for the compensation app.

Verifies that Company A cannot read or write Company B's compensation data.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.access.models import Role
from apps.accounts.models import User
from apps.companies.models import Company
from apps.employees.models import Employee

from ..models import SalaryComponent, SalaryStructure, SalaryStructureLine


class CompensationTenantIsolationTest(TestCase):
    def setUp(self):
        # Company A
        self.company_a = Company.objects.create(
            name="Company A", subdomain="ctenant-a", status="active",
        )
        self.role_a = Role.objects.create(
            name="Admin A", code="company_admin",
            scope="company", is_system_role=True,
        )
        self.user_a = User.objects.create_user(
            email="admin@ca.com", password="Pass123!",
            company=self.company_a, user_scope="company",
            status="active", role=self.role_a,
        )
        self.comp_a = SalaryComponent.objects.create(
            company=self.company_a, name="Basic A", code="BASIC",
            component_type="earning", category="basic",
        )
        self.struct_a = SalaryStructure.objects.create(
            company=self.company_a, name="Std A", code="STD",
        )

        # Company B
        self.company_b = Company.objects.create(
            name="Company B", subdomain="ctenant-b", status="active",
        )
        self.role_b = Role.objects.create(
            name="Admin B", code="company_admin_b",
            scope="company", is_system_role=True,
        )
        self.user_b = User.objects.create_user(
            email="admin@cb.com", password="Pass123!",
            company=self.company_b, user_scope="company",
            status="active", role=self.role_b,
        )
        self.comp_b = SalaryComponent.objects.create(
            company=self.company_b, name="Basic B", code="BASIC",
            component_type="earning", category="basic",
        )
        self.struct_b = SalaryStructure.objects.create(
            company=self.company_b, name="Std B", code="STD",
        )

    def _client_a(self):
        c = APIClient()
        c.force_authenticate(user=self.user_a)
        return c

    def _client_b(self):
        c = APIClient()
        c.force_authenticate(user=self.user_b)
        return c

    # ---------- Components ----------
    def test_a_only_sees_own_components(self):
        resp = self._client_a().get("/api/v1/compensation/components/")
        names = [c["name"] for c in resp.data["results"]]
        self.assertIn("Basic A", names)
        self.assertNotIn("Basic B", names)

    def test_a_cannot_retrieve_b_component(self):
        resp = self._client_a().get(
            f"/api/v1/compensation/components/{self.comp_b.pk}/",
        )
        self.assertEqual(resp.status_code, 404)

    # ---------- Structures ----------
    def test_a_only_sees_own_structures(self):
        resp = self._client_a().get("/api/v1/compensation/structures/")
        names = [s["name"] for s in resp.data["results"]]
        self.assertIn("Std A", names)
        self.assertNotIn("Std B", names)

    def test_a_cannot_retrieve_b_structure(self):
        resp = self._client_a().get(
            f"/api/v1/compensation/structures/{self.struct_b.pk}/",
        )
        self.assertEqual(resp.status_code, 404)

    # ---------- Preview isolation ----------
    def test_a_cannot_preview_b_structure(self):
        resp = self._client_a().post("/api/v1/compensation/preview/", {
            "structure_id": str(self.struct_b.pk),
            "annual_ctc": "1200000",
        }, format="json")
        self.assertEqual(resp.status_code, 404)
