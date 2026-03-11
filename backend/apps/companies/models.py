"""
Company and tenant models for multi-tenant Payroll SaaS.
"""
from django.conf import settings
from django.db import models

from apps.common.models import TimestampedModel


class Company(TimestampedModel):
    """
    Represents a company (tenant) in the system.
    All payroll data is scoped to a company.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        DISABLED = "disabled", "Disabled"

    name = models.CharField(max_length=255)
    legal_name = models.CharField(max_length=255, blank=True, default="")
    display_name = models.CharField(max_length=255, blank=True, default="")
    tax_id = models.CharField(max_length=50, blank=True, default="")
    country_code = models.CharField(
        max_length=2,
        default="US",
        help_text="ISO 3166-1 alpha-2 country code",
    )
    timezone = models.CharField(max_length=63, default="UTC")
    currency = models.CharField(
        max_length=3,
        default="USD",
        help_text="ISO 4217 currency code",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    subdomain = models.CharField(
        max_length=63,
        unique=True,
        blank=True,
        null=True,
        help_text="Unique subdomain identifier for the company",
    )
    primary_contact_email = models.EmailField(blank=True, default="")
    primary_contact_name = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="", help_text="Internal notes")

    # Lifecycle timestamps
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_companies",
    )
    activated_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    disabled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Company"
        verbose_name_plural = "Companies"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE


class CompanySettings(TimestampedModel):
    """
    Per-company configuration. One-to-one with Company.
    """

    class PayrollFrequency(models.TextChoices):
        WEEKLY = "weekly", "Weekly"
        BIWEEKLY = "biweekly", "Bi-Weekly"
        SEMIMONTHLY = "semimonthly", "Semi-Monthly"
        MONTHLY = "monthly", "Monthly"

    company = models.OneToOneField(
        Company,
        on_delete=models.CASCADE,
        related_name="settings",
    )
    payroll_frequency = models.CharField(
        max_length=20,
        choices=PayrollFrequency.choices,
        default=PayrollFrequency.MONTHLY,
    )
    pay_day = models.PositiveSmallIntegerField(
        default=25,
        help_text="Day of the month (1-31) when payroll is processed",
    )
    overtime_multiplier = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=1.50,
    )
    work_hours_per_day = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=8.00,
    )
    work_days_per_week = models.PositiveSmallIntegerField(default=5)
    default_language = models.CharField(max_length=10, default="en")
    date_format = models.CharField(max_length=20, default="YYYY-MM-DD")
    feature_flags = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Company Settings"
        verbose_name_plural = "Company Settings"

    def __str__(self):
        return f"Settings for {self.company.name}"
