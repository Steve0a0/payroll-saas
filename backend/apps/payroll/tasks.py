"""
Celery tasks for payroll import processing.

These tasks allow CSV processing to happen asynchronously when
the upload volume is large.  For the MVP the views invoke the
import service synchronously, but these tasks are available
for async dispatch if needed.
"""
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
)
def process_attendance_upload_task(self, batch_id: str, actor_id: str | None = None):
    """
    Async processing of an attendance CSV upload batch.

    Args:
        batch_id: UUID of the UploadBatch to process.
        actor_id: UUID of the user who initiated the upload.
    """
    from apps.accounts.models import User
    from apps.payroll.imports import (
        generate_error_report_csv,
        process_attendance_csv,
    )
    from apps.payroll.models import UploadBatch, UploadStatus

    try:
        batch = UploadBatch.objects.select_related(
            "company", "pay_period",
        ).get(pk=batch_id)
    except UploadBatch.DoesNotExist:
        logger.error("UploadBatch %s not found — skipping.", batch_id)
        return

    if batch.status not in (UploadStatus.RECEIVED, UploadStatus.VALIDATING):
        logger.info(
            "Batch %s already processed (status=%s) — skipping.",
            batch_id, batch.status,
        )
        return

    actor = None
    if actor_id:
        actor = User.objects.filter(pk=actor_id).first()

    try:
        batch = process_attendance_csv(
            batch=batch, actor=actor,
        )
        if batch.failed_rows > 0:
            generate_error_report_csv(batch)
        logger.info(
            "Attendance batch %s processed: %d/%d success.",
            batch_id, batch.success_rows, batch.total_rows,
        )
    except Exception as exc:
        logger.exception("Attendance batch %s failed: %s", batch_id, exc)
        batch.status = UploadStatus.FAILED
        batch.notes = f"Task error: {exc}"
        batch.save(update_fields=["status", "notes", "updated_at"])
        raise self.retry(exc=exc)


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
)
def process_variable_input_upload_task(
    self, batch_id: str, actor_id: str | None = None,
):
    """
    Async processing of a variable-input CSV upload batch.

    Args:
        batch_id: UUID of the UploadBatch to process.
        actor_id: UUID of the user who initiated the upload.
    """
    from apps.accounts.models import User
    from apps.payroll.imports import (
        generate_error_report_csv,
        process_variable_input_csv,
    )
    from apps.payroll.models import UploadBatch, UploadStatus

    try:
        batch = UploadBatch.objects.select_related(
            "company", "pay_period",
        ).get(pk=batch_id)
    except UploadBatch.DoesNotExist:
        logger.error("UploadBatch %s not found — skipping.", batch_id)
        return

    if batch.status not in (UploadStatus.RECEIVED, UploadStatus.VALIDATING):
        logger.info(
            "Batch %s already processed (status=%s) — skipping.",
            batch_id, batch.status,
        )
        return

    actor = None
    if actor_id:
        actor = User.objects.filter(pk=actor_id).first()

    try:
        batch = process_variable_input_csv(
            batch=batch, actor=actor,
        )
        if batch.failed_rows > 0:
            generate_error_report_csv(batch)
        logger.info(
            "Variable input batch %s processed: %d/%d success.",
            batch_id, batch.success_rows, batch.total_rows,
        )
    except Exception as exc:
        logger.exception(
            "Variable input batch %s failed: %s", batch_id, exc,
        )
        batch.status = UploadStatus.FAILED
        batch.notes = f"Task error: {exc}"
        batch.save(update_fields=["status", "notes", "updated_at"])
        raise self.retry(exc=exc)
