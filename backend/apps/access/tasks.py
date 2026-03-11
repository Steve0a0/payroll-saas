"""
Celery tasks for the access app.
"""
import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_invitation_email(self, invitation_id: str, raw_token: str):
    """
    Send the invitation email with the acceptance link.
    """
    from apps.access.models import UserInvitation

    try:
        invitation = UserInvitation.objects.select_related(
            "company", "role", "invited_by"
        ).get(pk=invitation_id)
    except UserInvitation.DoesNotExist:
        logger.error("Invitation %s not found, skipping email.", invitation_id)
        return

    if invitation.status != UserInvitation.Status.PENDING:
        logger.info("Invitation %s is no longer pending, skipping email.", invitation_id)
        return

    base_url = getattr(settings, "INVITATION_URL_BASE", "http://localhost:3000/invitations/accept")
    accept_url = f"{base_url}?token={raw_token}"

    subject = f"You're invited to join {invitation.company.name}"
    message = (
        f"Hi,\n\n"
        f"{invitation.invited_by.full_name if invitation.invited_by else 'An administrator'} "
        f"has invited you to join {invitation.company.name}"
        f"{' as ' + invitation.role.name if invitation.role else ''}.\n\n"
        f"Click the link below to accept your invitation:\n"
        f"{accept_url}\n\n"
        f"This invitation expires on {invitation.expires_at.strftime('%B %d, %Y at %H:%M UTC')}.\n\n"
        f"If you did not expect this invitation, you can safely ignore this email."
    )

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.email],
            fail_silently=False,
        )
        logger.info("Invitation email sent to %s for company %s",
                     invitation.email, invitation.company.name)
    except Exception as exc:
        logger.exception("Failed to send invitation email to %s", invitation.email)
        raise self.retry(exc=exc)


@shared_task
def expire_stale_invitations():
    """
    Periodic task: expire all pending invitations past their expiry date.
    Scheduled via CELERY_BEAT_SCHEDULE.
    """
    from apps.access.services import expire_stale_invitations_bulk
    count = expire_stale_invitations_bulk()
    logger.info("Expired %d stale invitations.", count)
    return count
