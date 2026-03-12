"""
Payroll Calendar & Pay Periods models + Attendance / Variable Input models.

PayrollCalendar — defines how a company structures its payroll cycles
(monthly, weekly, etc.), timezone, pay-day, cut-off day.

PayPeriod — individual time slices within a financial year, generated
from a calendar. Each period follows the status lifecycle:
   OPEN → LOCKED → CLOSED   (with optional unlock back to OPEN)

AttendanceInput — per-employee, per-pay-period attendance data.
VariableInput   — per-employee, per-pay-period variable earnings/deductions.
UploadBatch     — history & status tracking for CSV / API imports.
UploadRowError  — per-row error details for failed import rows.
"""
from django.conf import settings
from django.db import models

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


# ------------------------------------------------------------------ enums (inputs)


class InputSource(models.TextChoices):
    MANUAL = "manual", "Manual"
    CSV_UPLOAD = "csv_upload", "CSV Upload"
    API_SYNC = "api_sync", "API Sync"


class UploadType(models.TextChoices):
    ATTENDANCE = "attendance", "Attendance"
    VARIABLE_INPUT = "variable_input", "Variable Input"


class UploadStatus(models.TextChoices):
    RECEIVED = "received", "Received"
    VALIDATING = "validating", "Validating"
    FAILED = "failed", "Failed"
    PARTIAL = "partial", "Partial Import"
    IMPORTED = "imported", "Imported"


# ------------------------------------------------------------------ helpers


def _upload_to_payroll(instance, filename):
    """
    Company-scoped, private upload path.
    media/private/payroll/<company_id>/uploads/<filename>
    """
    return f"private/payroll/{instance.company_id}/uploads/{filename}"


def _upload_to_error_report(instance, filename):
    return (
        f"private/payroll/{instance.company_id}/"
        f"error_reports/{filename}"
    )


# ------------------------------------------------------------------ AttendanceInput


class AttendanceInput(TimestampedModel):
    """
    Per-employee, per-pay-period attendance record.
    One row per (company, pay_period, employee).
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="attendance_inputs",
    )
    pay_period = models.ForeignKey(
        PayPeriod,
        on_delete=models.CASCADE,
        related_name="attendance_inputs",
    )
    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.CASCADE,
        related_name="attendance_inputs",
    )
    paid_days = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="Full/half paid days in the period.",
    )
    lop_days = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="Loss-of-pay days.",
    )
    overtime_hours = models.DecimalField(
        max_digits=6, decimal_places=2, default=0,
    )
    shift_allowance_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
    )
    source = models.CharField(
        max_length=20,
        choices=InputSource.choices,
        default=InputSource.MANUAL,
    )
    uploaded_batch = models.ForeignKey(
        "payroll.UploadBatch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_rows",
    )
    remarks = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_by = models.ForeignKey(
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
                fields=["company", "pay_period", "employee"],
                name="uq_attendance_company_period_employee",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "pay_period"]),
            models.Index(fields=["company", "employee"]),
        ]

    def __str__(self):
        return (
            f"Attendance {self.employee_id} – "
            f"Period {self.pay_period_id}"
        )

    def clean(self):
        from django.core.exceptions import ValidationError

        errors = {}
        if self.paid_days < 0:
            errors["paid_days"] = "Must be >= 0."
        if self.lop_days < 0:
            errors["lop_days"] = "Must be >= 0."
        if self.overtime_hours < 0:
            errors["overtime_hours"] = "Must be >= 0."
        if self.shift_allowance_amount < 0:
            errors["shift_allowance_amount"] = "Must be >= 0."
        if errors:
            raise ValidationError(errors)


# ------------------------------------------------------------------ VariableInput


class VariableInput(TimestampedModel):
    """
    Per-employee, per-pay-period variable earning or deduction.
    One row per (company, pay_period, employee, component).
    """

    class InputType(models.TextChoices):
        EARNING = "earning", "Earning"
        DEDUCTION = "deduction", "Deduction"

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="variable_inputs",
    )
    pay_period = models.ForeignKey(
        PayPeriod,
        on_delete=models.CASCADE,
        related_name="variable_inputs",
    )
    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.CASCADE,
        related_name="variable_inputs",
    )
    component = models.ForeignKey(
        "compensation.SalaryComponent",
        on_delete=models.CASCADE,
        related_name="variable_inputs",
        help_text="Must be an active salary component owned by the same company.",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    input_type = models.CharField(
        max_length=12,
        choices=InputType.choices,
        blank=True,
        default="",
        help_text="Auto-derived from component if blank.",
    )
    description = models.TextField(blank=True, default="")
    source = models.CharField(
        max_length=20,
        choices=InputSource.choices,
        default=InputSource.MANUAL,
    )
    uploaded_batch = models.ForeignKey(
        "payroll.UploadBatch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="variable_rows",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_by = models.ForeignKey(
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
                fields=["company", "pay_period", "employee", "component"],
                name="uq_variable_company_period_employee_component",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "pay_period"]),
            models.Index(fields=["company", "employee"]),
            models.Index(fields=["company", "component"]),
        ]

    def __str__(self):
        return (
            f"Variable {self.component_id} – "
            f"Employee {self.employee_id} – "
            f"Period {self.pay_period_id}"
        )

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.amount < 0:
            raise ValidationError(
                {"amount": "Amount must be >= 0 for MVP."}
            )


# ------------------------------------------------------------------ UploadBatch


class UploadBatch(TimestampedModel):
    """
    Tracks every CSV / API import batch for audit and history.
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="upload_batches",
    )
    pay_period = models.ForeignKey(
        PayPeriod,
        on_delete=models.CASCADE,
        related_name="upload_batches",
    )
    upload_type = models.CharField(
        max_length=20,
        choices=UploadType.choices,
    )
    source = models.CharField(
        max_length=20,
        default="csv",
        help_text="csv, excel, api",
    )
    status = models.CharField(
        max_length=20,
        choices=UploadStatus.choices,
        default=UploadStatus.RECEIVED,
        db_index=True,
    )
    file = models.FileField(
        upload_to=_upload_to_payroll,
        blank=True,
        null=True,
        help_text="Uploaded CSV/Excel.",
    )
    error_report = models.FileField(
        upload_to=_upload_to_error_report,
        blank=True,
        null=True,
        help_text="Generated error report for partial/failed imports.",
    )
    total_rows = models.PositiveIntegerField(default=0)
    success_rows = models.PositiveIntegerField(default=0)
    failed_rows = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["company", "pay_period", "upload_type"]
            ),
            models.Index(fields=["company", "status"]),
        ]

    def __str__(self):
        return (
            f"{self.get_upload_type_display()} batch – "
            f"{self.get_status_display()} – "
            f"Period {self.pay_period_id}"
        )


# ------------------------------------------------------------------ UploadRowError


class UploadRowError(TimestampedModel):
    """Row-level error captured during import processing."""

    batch = models.ForeignKey(
        UploadBatch,
        on_delete=models.CASCADE,
        related_name="row_errors",
    )
    row_number = models.PositiveIntegerField()
    employee_code = models.CharField(
        max_length=30, blank=True, default="",
    )
    raw_row = models.JSONField(
        default=dict, blank=True,
        help_text="Original row data (sanitised).",
    )
    errors = models.JSONField(
        default=dict, blank=True,
        help_text="Validation error details.",
    )

    class Meta:
        ordering = ["row_number"]
        indexes = [
            models.Index(fields=["batch", "row_number"]),
        ]

    def __str__(self):
        return f"Row {self.row_number} – Batch {self.batch_id}"
