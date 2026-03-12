"""
Validators for payroll inputs — attendance, variable inputs, and imports.

Centralised validation keeps services and serializers thin.
"""
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError

# ---- constants --------------------------------------------------------

MAX_UPLOAD_FILE_SIZE_MB = 10
ALLOWED_UPLOAD_EXTENSIONS = {"csv"}
ATTENDANCE_CSV_HEADERS = {
    "employee_id", "paid_days", "lop_days", "overtime_hours",
    "shift_allowance_amount",
}
VARIABLE_INPUT_CSV_HEADERS = {
    "employee_id", "component_code", "amount",
}


# ---- file validators --------------------------------------------------

def validate_upload_file(file) -> None:
    """
    Validate uploaded payroll file (extension + size).

    TODO: integrate ClamAV or a third-party virus scanning service
          to scan uploaded files before processing.  Until then,
          we reject non-CSV extensions and enforce size limits.
    """
    if not file:
        raise ValidationError("No file provided.")
    ext = file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file type '.{ext}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}."
        )
    limit = MAX_UPLOAD_FILE_SIZE_MB * 1024 * 1024
    if file.size > limit:
        raise ValidationError(
            f"File too large ({file.size / (1024 * 1024):.1f} MB). "
            f"Max allowed: {MAX_UPLOAD_FILE_SIZE_MB} MB."
        )


# ---- attendance row validators ----------------------------------------

def validate_attendance_row(
    row: dict,
    *,
    row_number: int,
    company_employee_ids: set[str],
    calendar_days: int | None = None,
) -> list[str]:
    """
    Validate a single attendance CSV row.
    Returns a list of error strings (empty == valid).
    """
    errors: list[str] = []
    emp_id = str(row.get("employee_id", "")).strip()
    if not emp_id:
        errors.append("employee_id is required.")
    elif emp_id not in company_employee_ids:
        errors.append(
            f"employee_id '{emp_id}' not found in this company."
        )

    for field in ("paid_days", "lop_days", "overtime_hours",
                  "shift_allowance_amount"):
        raw = row.get(field, "0")
        try:
            val = Decimal(str(raw).strip() or "0")
        except (InvalidOperation, ValueError):
            errors.append(f"{field}: invalid number '{raw}'.")
            continue
        if val < 0:
            errors.append(f"{field}: must be >= 0.")

    # Optional: paid_days + lop_days <= calendar_days
    if calendar_days is not None and not errors:
        try:
            pd = Decimal(str(row.get("paid_days", "0")).strip() or "0")
            ld = Decimal(str(row.get("lop_days", "0")).strip() or "0")
            if pd + ld > calendar_days:
                errors.append(
                    f"paid_days + lop_days ({pd + ld}) exceeds "
                    f"calendar days ({calendar_days})."
                )
        except (InvalidOperation, ValueError):
            pass  # already caught above

    return errors


# ---- variable input row validators ------------------------------------

def validate_variable_input_row(
    row: dict,
    *,
    row_number: int,
    company_employee_ids: set[str],
    company_component_codes: set[str],
) -> list[str]:
    """
    Validate a single variable-input CSV row.
    Returns a list of error strings (empty == valid).
    """
    errors: list[str] = []
    emp_id = str(row.get("employee_id", "")).strip()
    if not emp_id:
        errors.append("employee_id is required.")
    elif emp_id not in company_employee_ids:
        errors.append(
            f"employee_id '{emp_id}' not found in this company."
        )

    comp_code = str(row.get("component_code", "")).strip()
    if not comp_code:
        errors.append("component_code is required.")
    elif comp_code not in company_component_codes:
        errors.append(
            f"component_code '{comp_code}' not found or inactive."
        )

    raw_amt = row.get("amount", "")
    try:
        amt = Decimal(str(raw_amt).strip())
    except (InvalidOperation, ValueError):
        errors.append(f"amount: invalid number '{raw_amt}'.")
    else:
        if amt < 0:
            errors.append("amount: must be >= 0.")

    return errors
