"""
Claims & Reimbursements models.

ClaimType     — company-defined reimbursable expense categories.
Claim         — individual expense claim submitted by an employee.
ClaimAttachment — receipt / proof files attached to a claim.
ClaimActionLog  — immutable action history for every claim state change.
"""
from django.conf import settings
from django.db import models

from apps.common.models import TimestampedModel


# ------------------------------------------------------------------ enums

class Taxability(models.TextChoices):
    TAXABLE = "taxable", "Taxable"
    NON_TAXABLE = "non_taxable", "Non-Taxable"
    PARTIAL = "partial", "Partial"


class ClaimStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under Review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    PAID = "paid", "Paid"
    CANCELLED = "cancelled", "Cancelled"


class ClaimAction(models.TextChoices):
    CREATED = "created", "Created"
    UPDATED = "updated", "Updated"
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Moved to Review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"
    PAY_PERIOD_ASSIGNED = "pay_period_assigned", "Pay Period Assigned"
    MAPPED_TO_PAYROLL = "mapped_to_payroll", "Mapped to Payroll"
    MARKED_PAID = "marked_paid", "Marked Paid"
    ATTACHMENT_UPLOADED = "attachment_uploaded", "Attachment Uploaded"
    ATTACHMENT_DELETED = "attachment_deleted", "Attachment Deleted"


# Valid status transitions: from_status -> set of allowed to_statuses
CLAIM_TRANSITIONS: dict[str, set[str]] = {
    ClaimStatus.DRAFT: {ClaimStatus.SUBMITTED, ClaimStatus.CANCELLED},
    ClaimStatus.SUBMITTED: {
        ClaimStatus.UNDER_REVIEW,
        ClaimStatus.APPROVED,
        ClaimStatus.REJECTED,
        ClaimStatus.CANCELLED,
    },
    ClaimStatus.UNDER_REVIEW: {
        ClaimStatus.APPROVED,
        ClaimStatus.REJECTED,
    },
    ClaimStatus.APPROVED: {ClaimStatus.PAID, ClaimStatus.CANCELLED},
    ClaimStatus.REJECTED: set(),
    ClaimStatus.PAID: set(),
    ClaimStatus.CANCELLED: set(),
}


# ------------------------------------------------------------------ helpers

def _upload_to_claim_attachment(instance, filename):
    return (
        f"private/claims/{instance.company_id}/"
        f"{instance.claim_id}/{filename}"
    )


# ------------------------------------------------------------------ ClaimType

class ClaimType(TimestampedModel):
    """
    Company-defined reimbursable expense category.

    Examples: Travel, Meals, Fuel, Medical, Equipment, etc.
    The ``payout_component`` links to a SalaryComponent used when mapping
    approved claims into payroll variable inputs.
    """
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="claim_types",
    )
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    taxability = models.CharField(
        max_length=15,
        choices=Taxability.choices,
        default=Taxability.NON_TAXABLE,
    )
    max_amount_per_claim = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Optional per-claim ceiling.",
    )
    max_amount_per_month = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Optional monthly ceiling per employee.",
    )
    requires_receipt = models.BooleanField(default=True)
    requires_approval = models.BooleanField(default=True)
    payout_component = models.ForeignKey(
        "compensation.SalaryComponent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="claim_types",
        help_text="SalaryComponent used for payroll variable-input mapping.",
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="uq_claimtype_company_code",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


# ------------------------------------------------------------------ Claim

class Claim(TimestampedModel):
    """
    Individual expense claim submitted by an employee.

    Lifecycle: DRAFT → SUBMITTED → (UNDER_REVIEW) → APPROVED → PAID
               Any editable state may also → CANCELLED.
    """
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="claims",
    )
    employee = models.ForeignKey(
        "employees.Employee",
        on_delete=models.CASCADE,
        related_name="claims",
    )
    claim_type = models.ForeignKey(
        ClaimType,
        on_delete=models.PROTECT,
        related_name="claims",
    )
    claim_date = models.DateField(
        help_text="Date the expense was incurred.",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    claimed_amount = models.DecimalField(max_digits=12, decimal_places=2)
    approved_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
    )
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(
        max_length=15,
        choices=ClaimStatus.choices,
        default=ClaimStatus.DRAFT,
        db_index=True,
    )

    # Submission
    submitted_at = models.DateTimeField(null=True, blank=True)

    # Review / approval
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )
    approval_notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    # Payroll mapping
    pay_period = models.ForeignKey(
        "payroll.PayPeriod",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="claims",
    )
    variable_input = models.ForeignKey(
        "payroll.VariableInput",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="source_claims",
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    # Audit
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "employee", "status"]),
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "pay_period"]),
        ]

    def __str__(self):
        return f"Claim #{self.pk} – {self.title}"

    # ----- status helpers --------------------------------------------------

    def can_transition_to(self, new_status: str) -> bool:
        return new_status in CLAIM_TRANSITIONS.get(self.status, set())

    @property
    def is_editable(self):
        """Employee may edit the claim only in DRAFT."""
        return self.status == ClaimStatus.DRAFT

    def can_submit(self) -> bool:
        return self.can_transition_to(ClaimStatus.SUBMITTED)

    def can_approve(self) -> bool:
        return self.can_transition_to(ClaimStatus.APPROVED)

    def can_reject(self) -> bool:
        return self.can_transition_to(ClaimStatus.REJECTED)

    def can_cancel(self) -> bool:
        return self.can_transition_to(ClaimStatus.CANCELLED)


# ------------------------------------------------------------------ ClaimAttachment

class ClaimAttachment(TimestampedModel):
    """
    Receipt or proof file attached to a claim.
    Files are stored under ``private/claims/<company>/<claim>/``.
    """
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="claim_attachments",
    )
    claim = models.ForeignKey(
        Claim,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(upload_to=_upload_to_claim_attachment)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True, default="")
    file_size = models.PositiveIntegerField(default=0, help_text="Bytes")
    notes = models.TextField(blank=True, default="")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "claim"]),
        ]

    def __str__(self):
        return f"Attachment {self.original_filename} on Claim#{self.claim_id}"


# ------------------------------------------------------------------ ClaimActionLog

class ClaimActionLog(TimestampedModel):
    """
    Immutable audit trail for every claim status change or significant action.
    """
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="claim_action_logs",
    )
    claim = models.ForeignKey(
        Claim,
        on_delete=models.CASCADE,
        related_name="action_logs",
    )
    action = models.CharField(max_length=30, choices=ClaimAction.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="+",
    )
    from_status = models.CharField(
        max_length=15, choices=ClaimStatus.choices,
        blank=True, default="",
    )
    to_status = models.CharField(
        max_length=15, choices=ClaimStatus.choices,
        blank=True, default="",
    )
    notes = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "claim"]),
            models.Index(fields=["claim", "action"]),
        ]

    def __str__(self):
        return f"{self.action} on Claim#{self.claim_id} by {self.actor_id}"
