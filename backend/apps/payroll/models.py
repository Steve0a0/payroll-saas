"""
Payroll Calendar & Pay Periods models.

PayrollCalendar — defines how a company structures its payroll cycles
(monthly, weekly, etc.), timezone, pay-day, cut-off day.

PayPeriod — individual time slices within a financial year, generated
from a calendar. Each period follows the status lifecycle:
   OPEN → LOCKED → CLOSED   (with optional unlock back to OPEN)
"""
import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone as tz

from apps.common.models import TimestampedModel


# ------------------------------------------------------------------ enums


class PeriodType(models.TextChoices):
    MONTHLY = "monthly", "Monthly"
    # Extend later: WEEKLY, BIWEEKLY, SEMIMONTHLY


class PayPeriodStatus(models.TextChoices):
    OPEN = "open", "Open"
    LOCKED = "locked", "Locked"
    CLOSED = "closed", "Closed"


# ------------------------------------------------------------------ PayrollCalendar


class PayrollCalendar(TimestampedModel):
    """
    Defines the payroll cycle configuration for a company.
    A company may have multiple calendars (e.g. monthly staff, weekly labour).
    Exactly one calendar per company should be marked ``is_default=True``.
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="payroll_calendars",
    )
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True, default="")
    country_code = models.CharField(
        max_length=2,
        default="IN",
        help_text="ISO-3166 alpha-2. Affects FY logic (IN → Apr-Mar).",
    )
    timezone = models.CharField(
        max_length=63,
        default="Asia/Kolkata",
        help_text="IANA timezone for this calendar.",
    )
    period_type = models.CharField(
        max_length=20,
        choices=PeriodType.choices,
        default=PeriodType.MONTHLY,
    )
    pay_day = models.PositiveSmallIntegerField(
        default=1,
        help_text="Day of month salary is paid (1-28).",
    )
    cutoff_day = models.PositiveSmallIntegerField(
        default=25,
        help_text="Day of month attendance/data is cut off (1-28).",
    )
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(
        default=False,
        help_text="Mark ONE calendar per company as the default.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="uq_payrollcalendar_company_code",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


# ------------------------------------------------------------------ PayPeriod


class PayPeriod(TimestampedModel):
    """
    A single pay-period within a financial year, attached to a PayrollCalendar.

    Status lifecycle:
        OPEN  →  LOCKED  →  CLOSED
                   ↓ (unlock)
                  OPEN

    Only one period per calendar should be OPEN at any time (enforced in
    the service layer, not as a DB constraint, to allow flexibility).
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="pay_periods",
    )
    calendar = models.ForeignKey(
        PayrollCalendar,
        on_delete=models.CASCADE,
        related_name="periods",
    )

    # Financial-year identification
    financial_year_label = models.CharField(
        max_length=9,
        help_text="E.g. '2025-2026'.",
    )
    fy_start_year = models.PositiveSmallIntegerField(
        help_text="Start year of the FY, e.g. 2025 for FY 2025-2026.",
    )
    month = models.PositiveSmallIntegerField(
        help_text="Calendar month (1-12).",
    )

    # Date boundaries
    period_start = models.DateField()
    period_end = models.DateField()
    calendar_days = models.PositiveSmallIntegerField(
        help_text="Number of calendar days in the period.",
    )
    working_days = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Optional: working days (can be filled later).",
    )

    # Status lifecycle
    status = models.CharField(
        max_length=10,
        choices=PayPeriodStatus.choices,
        default=PayPeriodStatus.OPEN,
        db_index=True,
    )
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["fy_start_year", "month"]
        constraints = [
            models.UniqueConstraint(
                fields=["calendar", "fy_start_year", "month"],
                name="uq_payperiod_calendar_fy_month",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "calendar", "status"]),
            models.Index(fields=["calendar", "fy_start_year"]),
        ]

    def __str__(self):
        return f"{self.calendar.code} – {self.financial_year_label} M{self.month:02d}"

    @property
    def is_editable(self):
        """Only OPEN periods allow data edits."""
        return self.status == PayPeriodStatus.OPEN
