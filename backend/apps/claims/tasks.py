"""
Celery tasks for the Claims & Reimbursements app.

Notifications and background processing for claim events.
"""
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=30, acks_late=True)
def send_claim_submitted_notification(self, claim_id: str):
    """
    Notify approvers that a new claim has been submitted.
    Placeholder — wire up email/notification provider later.
    """
    try:
        from .models import Claim
        claim = Claim.objects.select_related(
            "employee", "claim_type", "company",
        ).get(pk=claim_id)
        logger.info(
            "Claim submitted notification: claim=%s employee=%s company=%s",
            claim.pk, claim.employee_id, claim.company_id,
        )
        # TODO: send email/push to approvers
    except Claim.DoesNotExist:
        logger.warning("Claim %s not found for notification.", claim_id)
    except Exception as exc:
        logger.exception("Error sending claim submitted notification.")
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=30, acks_late=True)
def send_claim_approved_notification(self, claim_id: str):
    """
    Notify employee that their claim has been approved.
    """
    try:
        from .models import Claim
        claim = Claim.objects.select_related("employee").get(pk=claim_id)
        logger.info(
            "Claim approved notification: claim=%s amount=%s",
            claim.pk, claim.approved_amount,
        )
        # TODO: send email to employee
    except Claim.DoesNotExist:
        logger.warning("Claim %s not found for notification.", claim_id)
    except Exception as exc:
        logger.exception("Error sending claim approved notification.")
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=30, acks_late=True)
def send_claim_rejected_notification(self, claim_id: str):
    """
    Notify employee that their claim has been rejected.
    """
    try:
        from .models import Claim
        claim = Claim.objects.select_related("employee").get(pk=claim_id)
        logger.info(
            "Claim rejected notification: claim=%s reason=%s",
            claim.pk, claim.rejection_reason[:100] if claim.rejection_reason else "",
        )
        # TODO: send email to employee
    except Claim.DoesNotExist:
        logger.warning("Claim %s not found for notification.", claim_id)
    except Exception as exc:
        logger.exception("Error sending claim rejected notification.")
        raise self.retry(exc=exc)
