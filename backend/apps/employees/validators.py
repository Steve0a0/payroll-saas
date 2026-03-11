"""
Validators for employee data.
"""
import re
from django.core.exceptions import ValidationError


def validate_pan(value: str) -> None:
    """Indian PAN: 5 letters, 4 digits, 1 letter."""
    if not value:
        return
    pattern = r"^[A-Z]{5}[0-9]{4}[A-Z]$"
    if not re.match(pattern, value.upper()):
        raise ValidationError("Invalid PAN format. Expected: ABCDE1234F")


def validate_aadhaar(value: str) -> None:
    """Indian Aadhaar: exactly 12 digits."""
    if not value:
        return
    if not re.match(r"^\d{12}$", value):
        raise ValidationError("Invalid Aadhaar number. Must be 12 digits.")


def validate_uan(value: str) -> None:
    """UAN (PF): exactly 12 digits."""
    if not value:
        return
    if not re.match(r"^\d{12}$", value):
        raise ValidationError("Invalid UAN. Must be 12 digits.")


def validate_ifsc(value: str) -> None:
    """Indian IFSC code: 4 letters, 0, 6 alphanumeric."""
    if not value:
        return
    if not re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", value.upper()):
        raise ValidationError("Invalid IFSC code format.")


def validate_employee_id(value: str) -> None:
    """Employee ID must be alphanumeric + hyphens/underscores, 1-30 chars."""
    if not value:
        raise ValidationError("Employee ID is required.")
    if not re.match(r"^[A-Za-z0-9_\-]+$", value):
        raise ValidationError("Employee ID may only contain letters, digits, hyphens, and underscores.")
