"""
CSV import services for payroll inputs.

Handles:
  - Parsing CSV files (attendance + variable inputs)
  - Row-level validation with error collection
  - Batch creation and finalisation
  - Error-row storage
"""
import csv
import io
import logging
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db import transaction

from apps.common.audit import log_audit_event
from apps.compensation.models import SalaryComponent
from apps.employees.models import Employee

from .models import (
    AttendanceInput,
    InputSource,
    UploadBatch,
    UploadRowError,
    UploadStatus,
    VariableInput,
)
from .services import assert_period_open, PeriodNotEditableError
from .validators import (
    ATTENDANCE_CSV_HEADERS,
    VARIABLE_INPUT_CSV_HEADERS,
    validate_attendance_row,
    validate_variable_input_row,
)

logger = logging.getLogger(__name__)


# ====================================================================
#  Upload batch lifecycle
# ====================================================================


def create_upload_batch(
    *,
    company,
    pay_period,
    upload_type: str,
    file=None,
    source: str = "csv",
    actor=None,
    request=None,
) -> UploadBatch:
    """Create a new upload batch in RECEIVED status."""
    batch = UploadBatch.objects.create(
        company=company,
        pay_period=pay_period,
        upload_type=upload_type,
        source=source,
        file=file,
        created_by=actor,
    )
    log_audit_event(
        action="upload_batch_created",
        category="data",
        actor=actor,
        target_type="UploadBatch",
        target_id=str(batch.pk),
        company=company,
        request=request,
        metadata={
            "upload_type": upload_type,
            "source": source,
            "pay_period_id": str(pay_period.pk),
        },
    )
    return batch


def finalize_batch(
    batch: UploadBatch,
    *,
    total: int,
    success: int,
    failed: int,
    actor=None,
    request=None,
) -> UploadBatch:
    """Update batch counters and set final status."""
    batch.total_rows = total
    batch.success_rows = success
    batch.failed_rows = failed
    if failed == total and total > 0:
        batch.status = UploadStatus.FAILED
    elif failed > 0:
        batch.status = UploadStatus.PARTIAL
    else:
        batch.status = UploadStatus.IMPORTED
    batch.save()

    log_audit_event(
        action=f"upload_batch_{batch.status}",
        category="data",
        actor=actor,
        target_type="UploadBatch",
        target_id=str(batch.pk),
        company=batch.company,
        request=request,
        metadata={
            "total": total,
            "success": success,
            "failed": failed,
        },
    )
    return batch


# ====================================================================
#  CSV parsing helpers
# ====================================================================


def _parse_csv(file_obj) -> list[dict]:
    """Read a CSV file into a list of dicts. Handles BOM."""
    file_obj.seek(0)
    raw = file_obj.read()
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw))
    return list(reader)


def _validate_headers(
    rows: list[dict],
    required: set[str],
) -> str | None:
    """Return error message if CSV headers are invalid, else None."""
    if not rows:
        return "CSV file is empty or has no data rows."
    actual = set(rows[0].keys())
    missing = required - actual
    if missing:
        return (
            f"Missing required CSV columns: "
            f"{', '.join(sorted(missing))}."
        )
    return None


# ====================================================================
#  Attendance CSV import
# ====================================================================


def process_attendance_csv(
    *,
    batch: UploadBatch,
    actor=None,
    request=None,
) -> UploadBatch:
    """
    Parse and import attendance CSV attached to *batch*.
    Valid rows are upserted; invalid rows are saved as UploadRowError.
    """
    try:
        assert_period_open(batch.pay_period)
    except PeriodNotEditableError as exc:
        batch.status = UploadStatus.FAILED
        batch.notes = str(exc)
        batch.save()
        return batch

    batch.status = UploadStatus.VALIDATING
    batch.save(update_fields=["status", "updated_at"])

    rows = _parse_csv(batch.file)
    header_err = _validate_headers(rows, ATTENDANCE_CSV_HEADERS)
    if header_err:
        batch.status = UploadStatus.FAILED
        batch.notes = header_err
        batch.total_rows = 0
        batch.save()
        return batch

    company = batch.company
    pay_period = batch.pay_period
    emp_ids = set(
        Employee.objects.filter(company=company)
        .values_list("employee_id", flat=True)
    )
    emp_map = {
        e.employee_id: e
        for e in Employee.objects.filter(company=company)
    }

    valid_rows = []
    total = len(rows)
    failed = 0

    with transaction.atomic():
        for idx, row in enumerate(rows, start=2):  # row 1 = header
            errs = validate_attendance_row(
                row,
                row_number=idx,
                company_employee_ids=emp_ids,
                calendar_days=pay_period.calendar_days,
            )
            if errs:
                UploadRowError.objects.create(
                    batch=batch,
                    row_number=idx,
                    employee_code=str(
                        row.get("employee_id", "")
                    ).strip(),
                    raw_row=_sanitise_row(row),
                    errors=errs,
                )
                failed += 1
                continue
            valid_rows.append(row)

        # Upsert valid rows
        for row in valid_rows:
            emp_code = str(row["employee_id"]).strip()
            emp = emp_map.get(emp_code)
            if not emp:
                continue
            AttendanceInput.objects.update_or_create(
                company=company,
                pay_period=pay_period,
                employee=emp,
                defaults={
                    "paid_days": Decimal(
                        str(row.get("paid_days", 0)).strip() or "0"
                    ),
                    "lop_days": Decimal(
                        str(row.get("lop_days", 0)).strip() or "0"
                    ),
                    "overtime_hours": Decimal(
                        str(row.get("overtime_hours", 0)).strip()
                        or "0"
                    ),
                    "shift_allowance_amount": Decimal(
                        str(
                            row.get("shift_allowance_amount", 0)
                        ).strip()
                        or "0"
                    ),
                    "source": InputSource.CSV_UPLOAD,
                    "uploaded_batch": batch,
                    "updated_by": actor,
                },
            )

    success = total - failed
    return finalize_batch(
        batch,
        total=total,
        success=success,
        failed=failed,
        actor=actor,
        request=request,
    )


# ====================================================================
#  Variable Input CSV import
# ====================================================================


def process_variable_input_csv(
    *,
    batch: UploadBatch,
    actor=None,
    request=None,
) -> UploadBatch:
    """
    Parse and import variable-input CSV attached to *batch*.
    Valid rows upserted; invalid rows saved as UploadRowError.
    """
    try:
        assert_period_open(batch.pay_period)
    except PeriodNotEditableError as exc:
        batch.status = UploadStatus.FAILED
        batch.notes = str(exc)
        batch.save()
        return batch

    batch.status = UploadStatus.VALIDATING
    batch.save(update_fields=["status", "updated_at"])

    rows = _parse_csv(batch.file)
    header_err = _validate_headers(rows, VARIABLE_INPUT_CSV_HEADERS)
    if header_err:
        batch.status = UploadStatus.FAILED
        batch.notes = header_err
        batch.total_rows = 0
        batch.save()
        return batch

    company = batch.company
    pay_period = batch.pay_period
    emp_ids = set(
        Employee.objects.filter(company=company)
        .values_list("employee_id", flat=True)
    )
    emp_map = {
        e.employee_id: e
        for e in Employee.objects.filter(company=company)
    }
    comp_codes = set(
        SalaryComponent.objects.filter(
            company=company, is_active=True
        ).values_list("code", flat=True)
    )
    comp_map = {
        c.code: c
        for c in SalaryComponent.objects.filter(
            company=company, is_active=True
        )
    }

    valid_rows = []
    total = len(rows)
    failed = 0

    with transaction.atomic():
        for idx, row in enumerate(rows, start=2):
            errs = validate_variable_input_row(
                row,
                row_number=idx,
                company_employee_ids=emp_ids,
                company_component_codes=comp_codes,
            )
            if errs:
                UploadRowError.objects.create(
                    batch=batch,
                    row_number=idx,
                    employee_code=str(
                        row.get("employee_id", "")
                    ).strip(),
                    raw_row=_sanitise_row(row),
                    errors=errs,
                )
                failed += 1
                continue
            valid_rows.append(row)

        for row in valid_rows:
            emp_code = str(row["employee_id"]).strip()
            comp_code = str(row["component_code"]).strip()
            emp = emp_map.get(emp_code)
            comp = comp_map.get(comp_code)
            if not emp or not comp:
                continue
            VariableInput.objects.update_or_create(
                company=company,
                pay_period=pay_period,
                employee=emp,
                component=comp,
                defaults={
                    "amount": Decimal(str(row["amount"]).strip()),
                    "description": str(
                        row.get("description", "")
                    ).strip(),
                    "source": InputSource.CSV_UPLOAD,
                    "uploaded_batch": batch,
                    "updated_by": actor,
                },
            )

    success = total - failed
    return finalize_batch(
        batch,
        total=total,
        success=success,
        failed=failed,
        actor=actor,
        request=request,
    )


# ====================================================================
#  Error report generation
# ====================================================================


def generate_error_report_csv(batch: UploadBatch) -> str | None:
    """
    Generate a CSV string of row errors for a batch.
    Saves the file to batch.error_report.
    Returns the CSV string, or None if no errors.
    """
    errors = batch.row_errors.order_by("row_number")
    if not errors.exists():
        return None

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "row_number", "employee_code", "errors",
    ])
    for err in errors:
        writer.writerow([
            err.row_number,
            err.employee_code,
            "; ".join(err.errors) if isinstance(err.errors, list)
            else str(err.errors),
        ])
    csv_str = output.getvalue()
    batch.error_report.save(
        f"errors_batch_{batch.pk}.csv",
        ContentFile(csv_str.encode("utf-8")),
        save=True,
    )
    return csv_str


# ====================================================================
#  Internal helpers
# ====================================================================


def _sanitise_row(row: dict) -> dict:
    """
    Return a copy of row suitable for JSON storage.
    Truncate very long values to avoid bloat.
    """
    return {
        k: str(v)[:500] for k, v in row.items()
    }
