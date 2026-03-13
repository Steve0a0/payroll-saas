"""
Validators for the claims app.

Centralised validation helpers used by services and serializers.
"""
from decimal import Decimal

from django.core.exceptions import ValidationError

# ----- attachment constraints ------------------------------------------------

MAX_CLAIM_ATTACHMENT_SIZE_MB = 10
MAX_CLAIM_ATTACHMENT_SIZE_BYTES = MAX_CLAIM_ATTACHMENT_SIZE_MB * 1024 * 1024

ALLOWED_CLAIM_ATTACHMENT_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt",
}


def validate_claim_attachment(file) -> None:
    """Validate uploaded claim receipt / proof file."""
    import os

    ext = os.path.splitext(file.name)[1].lower()
    if ext not in ALLOWED_CLAIM_ATTACHMENT_EXTENSIONS:
        raise ValidationError(
            f"File type '{ext}' is not allowed. "
            f"Accepted: {', '.join(sorted(ALLOWED_CLAIM_ATTACHMENT_EXTENSIONS))}"
        )

    if file.size > MAX_CLAIM_ATTACHMENT_SIZE_BYTES:
        raise ValidationError(
            f"File size {file.size} bytes exceeds the "
            f"{MAX_CLAIM_ATTACHMENT_SIZE_MB} MB limit."
        )


# ----- claim amount helpers --------------------------------------------------

def validate_claimed_amount(amount: Decimal) -> None:
    """claimed_amount must be positive."""
    if amount is None or amount <= 0:
        raise ValidationError("Claimed amount must be greater than zero.")


def validate_approved_amount(approved: Decimal, claimed: Decimal) -> None:
    """approved_amount must be > 0 and <= claimed_amount."""
    if approved is None or approved <= 0:
        raise ValidationError("Approved amount must be greater than zero.")
    if approved > claimed:
        raise ValidationError(
            "Approved amount cannot exceed claimed amount."
        )


def validate_claim_type_limit(
    claim_type, amount: Decimal,
) -> None:
    """
    Check per-claim ceiling defined on the claim type.
    Monthly ceiling is checked separately at the service layer because it
    requires querying existing claims for the month.
    """
    if (
        claim_type.max_amount_per_claim is not None
        and amount > claim_type.max_amount_per_claim
    ):
        raise ValidationError(
            f"Amount {amount} exceeds the per-claim limit of "
            f"{claim_type.max_amount_per_claim} for {claim_type.name}."
        )
