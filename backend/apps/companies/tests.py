"""
Tests for companies app — Company model, CompanySettings, management commands.
"""
import pytest
from django.core.management import call_command
from io import StringIO

from apps.companies.models import Company, CompanySettings
from apps.accounts.factories import CompanyFactory, CompanySettingsFactory


class TestCompanyModel:
    """Tests for the Company model."""

    def test_create_company(self):
        company = CompanyFactory()
        assert company.pk is not None
        assert company.status == Company.Status.ACTIVE

    def test_company_str(self):
        company = CompanyFactory(name="Acme Corp")
        assert str(company) == "Acme Corp"

    def test_subdomain_unique(self):
        CompanyFactory(subdomain="unique-test")
        with pytest.raises(Exception):
            CompanyFactory(subdomain="unique-test")


class TestCompanySettings:
    """Tests for the CompanySettings model."""

    def test_create_settings(self):
        settings = CompanySettingsFactory()
        assert settings.pk is not None
        assert settings.payroll_frequency == CompanySettings.PayrollFrequency.MONTHLY
        assert settings.pay_day == 25

    def test_settings_one_to_one(self):
        company = CompanyFactory()
        CompanySettings.objects.create(company=company)
        with pytest.raises(Exception):
            CompanySettings.objects.create(company=company)

    def test_settings_str(self):
        company = CompanyFactory(name="Test Co")
        settings = CompanySettings.objects.create(company=company)
        assert "Test Co" in str(settings)


class TestCreateDemoCompanyCommand:
    """Tests for the create_demo_company management command."""

    def test_creates_company(self):
        out = StringIO()
        call_command("create_demo_company", stdout=out)
        output = out.getvalue()
        assert "Created company" in output
        assert Company.objects.filter(subdomain="demo").exists()

    def test_idempotent(self):
        call_command("create_demo_company")
        out = StringIO()
        call_command("create_demo_company", stdout=out)
        assert "already exists" in out.getvalue()


class TestAuditLogModel:
    """Tests for AuditLog model."""

    def test_create_audit_log(self):
        from apps.common.models import AuditLog

        log = AuditLog.objects.create(
            action="test.action",
            category=AuditLog.Category.SYSTEM,
        )
        assert log.pk is not None
        assert log.action == "test.action"

    def test_audit_log_str(self):
        from apps.common.models import AuditLog

        log = AuditLog.objects.create(
            action="test.str",
            category=AuditLog.Category.AUTH,
        )
        assert "system" in str(log)  # no actor → "system"
        assert "test.str" in str(log)
