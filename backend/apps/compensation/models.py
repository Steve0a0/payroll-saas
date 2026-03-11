"""
Compensation models — SalaryComponent, SalaryStructure, SalaryStructureLine,
EmployeeSalaryAssignment.

Design notes
------------
* A **SalaryComponent** is a building block (e.g. Basic, HRA, PF).
* A **SalaryStructure** groups components into a named template.
* A **SalaryStructureLine** ties a component to a structure with a
  calculation type (flat amount, % of CTC, % of Basic, etc.).
* An **EmployeeSalaryAssignment** records *when* an employee was placed
  on a particular structure at a given CTC, with effective dating.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.common.models import TimestampedModel


# ---------------------------------------------------------------------------
# Salary Component
# ---------------------------------------------------------------------------
class SalaryComponent(TimestampedModel):
    """
    Atomic compensation element.  Can be an earning, a deduction, or an
    employer-side contribution (e.g. employer PF).
    """

    class ComponentType(models.TextChoices):
        EARNING = "earning", "Earning"
        DEDUCTION = "deduction", "Deduction"
        EMPLOYER_CONTRIBUTION = "employer_contribution", "Employer Contribution"

    class Category(models.TextChoices):
        BASIC = "basic", "Basic"
        HOUSE_RENT = "hra", "House Rent Allowance"
        DEARNESS = "da", "Dearness Allowance"
        CONVEYANCE = "conveyance", "Conveyance Allowance"
        MEDICAL = "medical", "Medical Allowance"
        SPECIAL = "special", "Special Allowance"
        BONUS = "bonus", "Bonus"
        PROVIDENT_FUND = "pf", "Provident Fund"
        ESIC = "esic", "ESIC"
        PROFESSIONAL_TAX = "pt", "Professional Tax"
        TDS = "tds", "TDS / Income Tax"
        LTA = "lta", "Leave Travel Allowance"
        REIMBURSEMENT = "reimbursement", "Reimbursement"
        OTHER = "other", "Other"

    class Taxability(models.TextChoices):
        TAXABLE = "taxable", "Fully Taxable"
        EXEMPT = "exempt", "Fully Exempt"
        PARTIAL = "partial", "Partially Taxable / Exempt"

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="salary_components",
    )
    name = models.CharField(max_length=120)
    code = models.CharField(
        max_length=30,
        help_text="Short code used in formulae and payslips",
    )
    component_type = models.CharField(
        max_length=25,
        choices=ComponentType.choices,
        default=ComponentType.EARNING,
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
    )

    # Tax / statutory flags
    taxability = models.CharField(
        max_length=10,
        choices=Taxability.choices,
        default=Taxability.TAXABLE,
        help_text="Tax treatment: fully taxable, fully exempt, or partially taxable",
    )
    is_statutory = models.BooleanField(
        default=False,
        help_text="Government-mandated component (PF, ESI, PT, etc.)",
    )
    show_on_payslip = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    # Payroll semantic flags (critical for Step 7/8 payroll & statutory engines)
    is_proratable = models.BooleanField(
        default=True,
        help_text="Prorated on loss-of-pay / mid-month joining/exit",
    )
    is_pf_wage = models.BooleanField(
        default=False,
        help_text="Included in PF wage calculation base",
    )
    is_esic_wage = models.BooleanField(
        default=False,
        help_text="Included in ESIC wage calculation base",
    )
    is_pt_wage = models.BooleanField(
        default=False,
        help_text="Included in Professional Tax wage base",
    )
    is_gross_component = models.BooleanField(
        default=True,
        help_text="Contributes to gross salary (earnings only)",
    )

    # Optionally fixed statutory rates
    statutory_rate = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
        help_text="Fixed statutory rate (e.g. 0.12 for 12% employer PF)",
    )

    description = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["component_type", "name"]
        unique_together = [("company", "code")]

    def __str__(self):
        return f"{self.name} ({self.code})"


# ---------------------------------------------------------------------------
# Salary Structure
# ---------------------------------------------------------------------------
class SalaryStructure(TimestampedModel):
    """
    Named template that defines how CTC is split across components.
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="salary_structures",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_salary_structures",
    )

    class Meta:
        ordering = ["name"]
        unique_together = [("company", "code")]

    def __str__(self):
        return f"{self.name} ({self.code})"


# ---------------------------------------------------------------------------
# Salary Structure Line
# ---------------------------------------------------------------------------
class SalaryStructureLine(TimestampedModel):
    """
    Maps a SalaryComponent to a SalaryStructure with a calculation rule.
    """

    class CalcType(models.TextChoices):
        FLAT = "flat", "Flat Amount"
        PCT_OF_CTC = "pct_ctc", "% of CTC"
        PCT_OF_BASIC = "pct_basic", "% of Basic"

    structure = models.ForeignKey(
        SalaryStructure,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    component = models.ForeignKey(
        SalaryComponent,
        on_delete=models.CASCADE,
        related_name="structure_lines",
    )
    calc_type = models.CharField(
        max_length=15,
        choices=CalcType.choices,
        default=CalcType.PCT_OF_CTC,
    )
    value = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0"),
        help_text="Flat amount or percentage (e.g. 40.0000 for 40%)",
    )
    formula = models.CharField(
        max_length=500,
        blank=True,
        default="",
        help_text="Reserved for future custom formula support",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "component__component_type"]
        unique_together = [("structure", "component")]

    def __str__(self):
        return f"{self.structure.code}→{self.component.code} ({self.calc_type}={self.value})"


# ---------------------------------------------------------------------------
# Employee Salary Assignment (effective-dated)
# ---------------------------------------------------------------------------
class EmployeeSalaryAssignment(TimestampedModel):
    """
    Records that an employee is on a particular salary structure at a
    given CTC, effective from a specific date.

    Effective-dating rules:
    * Only ONE assignment may be "current" per employee at a time.
    * The latest `effective_from <= today` where `is_active=True` wins.
    * `effective_to` is optional — NULL means "until superseded".
    """

    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.CASCADE,
        related_name="salary_assignments",
    )
    structure = models.ForeignKey(
        SalaryStructure,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    annual_ctc = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Annual cost-to-company in base currency",
    )
    effective_from = models.DateField()
    effective_to = models.DateField(
        null=True,
        blank=True,
        help_text="NULL means currently active (until superseded)",
    )
    is_active = models.BooleanField(default=True)
    reason = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text="Reason for assignment (new hire, promotion, revision, etc.)",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_salary_assignments",
    )

    class Meta:
        ordering = ["-effective_from"]
        indexes = [
            models.Index(fields=["employee", "effective_from"]),
            models.Index(fields=["employee", "is_active"]),
        ]

    def __str__(self):
        return (
            f"{self.employee} → {self.structure.code} "
            f"CTC={self.annual_ctc} from {self.effective_from}"
        )
