"""
Audit logging service — centralised helper for recording audit events.
"""
import logging
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpRequest

logger = logging.getLogger(__name__)


def _get_client_ip(request: Optional[HttpRequest]) -> Optional[str]:
    """Extract client IP from request, respecting X-Forwarded-For."""
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _get_user_agent(request: Optional[HttpRequest]) -> str:
    if request is None:
        return ""
    return request.META.get("HTTP_USER_AGENT", "")


def log_audit_event(
    *,
    action: str,
    category: str = "system",
    actor=None,
    target_type: str = "",
    target_id=None,
    company=None,
    request: Optional[HttpRequest] = None,
    metadata: Optional[dict] = None,
) -> None:
    """
    Create an audit log entry.

    Parameters
    ----------
    action : str          e.g. "user.login", "company.created"
    category : str        One of AuditLog.Category values
    actor : User | None   The user performing the action
    target_type : str     e.g. "User", "Company"
    target_id : UUID|None PK of the target object
    company : Company|None
    request : HttpRequest For IP / user-agent extraction
    metadata : dict       Extra context
    """
    from apps.common.models import AuditLog

    try:
        AuditLog.objects.create(
            action=action,
            category=category,
            actor=actor,
            target_type=target_type,
            target_id=target_id,
            company=company,
            ip_address=_get_client_ip(request),
            user_agent=_get_user_agent(request),
            metadata=metadata or {},
        )
    except Exception:
        logger.exception("Failed to write audit log: action=%s", action)


def log_auth_success(*, user, request: Optional[HttpRequest] = None) -> None:
    """Record a successful authentication event."""
    log_audit_event(
        action="auth.login.success",
        category="auth",
        actor=user,
        target_type="User",
        target_id=user.pk,
        company=getattr(user, "company", None),
        request=request,
        metadata={"email": user.email},
    )


def log_auth_failure(*, email: str, request: Optional[HttpRequest] = None, reason: str = "") -> None:
    """Record a failed authentication attempt."""
    log_audit_event(
        action="auth.login.failure",
        category="auth",
        request=request,
        metadata={"email": email, "reason": reason},
    )


def log_password_change(*, user, request: Optional[HttpRequest] = None) -> None:
    """Record a password change event."""
    log_audit_event(
        action="auth.password.changed",
        category="auth",
        actor=user,
        target_type="User",
        target_id=user.pk,
        company=getattr(user, "company", None),
        request=request,
    )


def log_user_created(*, actor, user, request: Optional[HttpRequest] = None) -> None:
    """Record user creation."""
    log_audit_event(
        action="user.created",
        category="user",
        actor=actor,
        target_type="User",
        target_id=user.pk,
        company=getattr(user, "company", None),
        request=request,
        metadata={"email": user.email, "scope": user.user_scope},
    )


def log_company_created(*, actor, company, request: Optional[HttpRequest] = None) -> None:
    """Record company creation."""
    log_audit_event(
        action="company.created",
        category="company",
        actor=actor,
        target_type="Company",
        target_id=company.pk,
        company=company,
        request=request,
        metadata={"name": company.name},
    )
