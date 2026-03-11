"""
Employee Master models — Department, Designation, Employee, EmployeeBankDetail,
EmployeeStatutoryDetail, EmployeeDocument.
"""
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models

from apps.common.models import TimestampedModel


# ---------------------------------------------------------------------------
# File upload validators
# ---------------------------------------------------------------------------
ALLOWED_DOCUMENT_EXTENSIONS = [
    "pdf", "doc", "docx", "xls", "xlsx", "csv",
    "jpg", "jpeg", "png", "gif", "bmp", "webp",
    "txt", "rtf", "odt", "ods",
]

MAX_UPLOAD_SIZE_MB = 10


def validate_file_size(file):
    """Reject uploads larger than MAX_UPLOAD_SIZE_MB."""
    limit = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file.size > limit:
        raise ValidationError(
            f"File size must not exceed {MAX_UPLOAD_SIZE_MB} MB. "
            f"Uploaded file is {file.size / (1024 * 1024):.1f} MB."
        )


# ---------------------------------------------------------------------------
# Department
# ---------------------------------------------------------------------------
class Department(TimestampedModel):
    """Organisational department within a company."""

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="departments",
    )
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, blank=True, default="")
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    head = models.ForeignKey(
        "employees.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("company", "code")]
        verbose_name_plural = "departments"

    def __str__(self):
        return f"{self.name} ({self.company_id})"


# ---------------------------------------------------------------------------
# Designation / Grade
# ---------------------------------------------------------------------------
class Designation(TimestampedModel):
    """Job title / designation within a company."""

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="designations",
    )
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, blank=True, default="")
    level = models.PositiveSmallIntegerField(
        default=0,
        help_text="Seniority level (0 = entry, higher = senior)",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["level", "name"]
        unique_together = [("company", "code")]
        verbose_name_plural = "designations"

    def __str__(self):
        return self.name


class Grade(TimestampedModel):
    """Pay grade / band within a company."""

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="grades",
    )
    name = models.CharField(max_length=60)
    code = models.CharField(max_length=30, blank=True, default="")
    rank = models.PositiveSmallIntegerField(
        default=0,
        help_text="Numeric rank for ordering (lower = junior)",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["rank", "name"]
        unique_together = [("company", "code")]

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# Location
# ---------------------------------------------------------------------------
class Location(TimestampedModel):
    """Work location or branch office."""

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="locations",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30, blank=True, default="")
    address_line1 = models.CharField(max_length=255, blank=True, default="")
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=2, default="IN", help_text="ISO 3166-1 alpha-2")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("company", "code")]

    def __str__(self):
        return f"{self.name} – {self.city}"


# ---------------------------------------------------------------------------
# Employee
# ---------------------------------------------------------------------------
class Employee(TimestampedModel):
    """Core employee record — the backbone of the payroll system."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        ON_NOTICE = "on_notice", "On Notice"
        ON_LEAVE = "on_leave", "On Leave"
        SUSPENDED = "suspended", "Suspended"
        TERMINATED = "terminated", "Terminated"
        RETIRED = "retired", "Retired"

    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        OTHER = "other", "Other"
        UNDISCLOSED = "undisclosed", "Prefer not to say"

    class MaritalStatus(models.TextChoices):
        SINGLE = "single", "Single"
        MARRIED = "married", "Married"
        DIVORCED = "divorced", "Divorced"
        WIDOWED = "widowed", "Widowed"

    class EmploymentType(models.TextChoices):
        FULL_TIME = "full_time", "Full Time"
        PART_TIME = "part_time", "Part Time"
        CONTRACT = "contract", "Contract"
        INTERN = "intern", "Intern"
        FREELANCE = "freelance", "Freelance"

    # ---- Tenant / relationship ----
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="employees",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
        help_text="Linked portal user account (optional)",
    )

    # ---- Identification ----
    employee_id = models.CharField(
        max_length=30,
        help_text="Company-assigned employee code / ID",
    )

    # ---- Personal info ----
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=12,
        choices=Gender.choices,
        default=Gender.UNDISCLOSED,
    )
    marital_status = models.CharField(
        max_length=10,
        choices=MaritalStatus.choices,
        blank=True,
        default="",
    )
    blood_group = models.CharField(max_length=5, blank=True, default="")

    # ---- Contact ----
    personal_email = models.EmailField(blank=True, default="")
    work_email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    emergency_contact_name = models.CharField(max_length=150, blank=True, default="")
    emergency_contact_phone = models.CharField(max_length=20, blank=True, default="")

    # ---- Address ----
    address_line1 = models.CharField(max_length=255, blank=True, default="")
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=2, default="IN")
    postal_code = models.CharField(max_length=20, blank=True, default="")

    # ---- Employment ----
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    designation = models.ForeignKey(
        Designation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    grade = models.ForeignKey(
        Grade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    reporting_manager = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )

    employment_type = models.CharField(
        max_length=15,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )
    date_of_joining = models.DateField(null=True, blank=True)
    date_of_confirmation = models.DateField(null=True, blank=True)
    date_of_exit = models.DateField(null=True, blank=True)
    notice_period_days = models.PositiveSmallIntegerField(default=0)

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    # ---- Meta / Notes ----
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["first_name", "last_name"]
        unique_together = [("company", "employee_id")]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "department"]),
            models.Index(fields=["company", "date_of_joining"]),
        ]

    def __str__(self):
        return f"{self.employee_id} – {self.full_name}"

    def clean(self):
        """Cross-field validation rules."""
        from django.core.exceptions import ValidationError

        errors = {}
        if self.date_of_exit and self.date_of_joining and self.date_of_exit < self.date_of_joining:
            errors["date_of_exit"] = "Exit date cannot be before joining date."
        if self.date_of_confirmation and self.date_of_joining and self.date_of_confirmation < self.date_of_joining:
            errors["date_of_confirmation"] = "Confirmation date cannot be before joining date."
        if self.status in (self.Status.TERMINATED, self.Status.RETIRED) and not self.date_of_exit:
            errors["date_of_exit"] = "Exit date is required for terminated/retired employees."
        if errors:
            raise ValidationError(errors)

    @property
    def full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join(p for p in parts if p)

    @property
    def is_active_employee(self):
        return self.status in (self.Status.ACTIVE, self.Status.ON_LEAVE, self.Status.ON_NOTICE)


# ---------------------------------------------------------------------------
# Employee Bank Details
# ---------------------------------------------------------------------------
class EmployeeBankDetail(TimestampedModel):
    """Bank account linked to an employee for salary disbursement."""

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="bank_details",
    )
    bank_name = models.CharField(max_length=150)
    branch_name = models.CharField(max_length=150, blank=True, default="")
    account_number = models.CharField(max_length=30)
    ifsc_code = models.CharField(max_length=11, blank=True, default="", help_text="Indian IFSC code")
    swift_code = models.CharField(max_length=11, blank=True, default="")
    account_type = models.CharField(
        max_length=20,
        default="savings",
        help_text="savings / current / salary",
    )
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "-created_at"]

    def __str__(self):
        return f"{self.bank_name} – {self.account_number[-4:]}"

    def save(self, *args, **kwargs):
        # Ensure only one primary account per employee
        if self.is_primary:
            EmployeeBankDetail.objects.filter(
                employee=self.employee, is_primary=True,
            ).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Employee Statutory Details (India-specific — extensible)
# ---------------------------------------------------------------------------
class EmployeeStatutoryDetail(TimestampedModel):
    """
    Statutory identification numbers for payroll compliance.
    Currently India-centric (PAN, Aadhaar, UAN, ESIC).
    """

    employee = models.OneToOneField(
        Employee,
        on_delete=models.CASCADE,
        related_name="statutory_detail",
    )
    pan = models.CharField(max_length=10, blank=True, default="", verbose_name="PAN")
    aadhaar = models.CharField(max_length=12, blank=True, default="", verbose_name="Aadhaar")
    uan = models.CharField(max_length=12, blank=True, default="", verbose_name="UAN (PF)")
    pf_number = models.CharField(max_length=22, blank=True, default="", verbose_name="PF Number")
    esic_number = models.CharField(max_length=17, blank=True, default="", verbose_name="ESIC Number")
    # International / generic
    tax_id = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="Generic tax identification number (non-India)",
    )
    social_security_number = models.CharField(max_length=30, blank=True, default="")

    class Meta:
        verbose_name = "Employee Statutory Detail"
        verbose_name_plural = "Employee Statutory Details"

    def __str__(self):
        return f"Statutory – {self.employee}"


# ---------------------------------------------------------------------------
# Employee Document (attachments)
# ---------------------------------------------------------------------------
class EmployeeDocument(TimestampedModel):
    """Uploaded document (ID proof, offer letter, contract, etc.)."""

    class DocType(models.TextChoices):
        ID_PROOF = "id_proof", "ID Proof"
        ADDRESS_PROOF = "address_proof", "Address Proof"
        OFFER_LETTER = "offer_letter", "Offer Letter"
        CONTRACT = "contract", "Contract"
        RELIEVING_LETTER = "relieving_letter", "Relieving Letter"
        PAYSLIP = "payslip", "Payslip"
        TAX_FORM = "tax_form", "Tax Form"
        OTHER = "other", "Other"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    title = models.CharField(max_length=200)
    doc_type = models.CharField(
        max_length=20,
        choices=DocType.choices,
        default=DocType.OTHER,
    )
    file = models.FileField(
        upload_to="employee_documents/%Y/%m/",
        validators=[
            FileExtensionValidator(allowed_extensions=ALLOWED_DOCUMENT_EXTENSIONS),
            validate_file_size,
        ],
    )
    description = models.TextField(blank=True, default="")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.doc_type})"
