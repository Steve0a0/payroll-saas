"""
Service layer for access-related operations.

All business logic for companies, invitations, role assignment, and user
lifecycle belongs here — views should stay thin.
"""
import logging
from datetime import timedelta
from typing import Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.access.models import Role, UserInvitation
from apps.common.audit import log_audit_event

logger = logging.getLogger(__name__)
User = get_user_model()


# ===================================================================
# Company lifecycle
# ===================================================================

def create_company(
    *,
    name: str,
    actor,
    legal_name: str = "",
    display_name: str = "",
    tax_id: str = "",
    country_code: str = "US",
    timezone_str: str = "UTC",
    currency: str = "USD",
    subdomain: str = "",
    primary_contact_email: str = "",
    primary_contact_name: str = "",
    notes: str = "",
    request=None,
):
    """
    Create a new company in DRAFT status with default settings.
    Returns (company, settings) tuple.
    """
    from apps.companies.models import Company, CompanySettings

    with transaction.atomic():
        company = Company.objects.create(
            name=name,
            legal_name=legal_name,
            display_name=display_name,
            tax_id=tax_id,
            country_code=country_code,
            timezone=timezone_str,
            currency=currency,
            status=Company.Status.DRAFT,
            subdomain=subdomain or None,
            primary_contact_email=primary_contact_email,
            primary_contact_name=primary_contact_name,
            notes=notes,
            created_by=actor,
        )
        company_settings = CompanySettings.objects.create(company=company)

        log_audit_event(
            action="company.created",
            category="company",
            actor=actor,
            target_type="Company",
            target_id=company.pk,
            company=company,
            request=request,
            metadata={"name": name, "subdomain": subdomain},
        )

    return company, company_settings


def activate_company(*, company, actor=None, request=None):
    """Transition company from DRAFT → ACTIVE."""
    from apps.companies.models import Company

    if company.status != Company.Status.DRAFT:
        raise ValueError(f"Cannot activate company in '{company.status}' status.")

    company.status = Company.Status.ACTIVE
    company.activated_at = timezone.now()
    company.save(update_fields=["status", "activated_at", "updated_at"])

    log_audit_event(
        action="company.activated",
        category="company",
        actor=actor,
        target_type="Company",
        target_id=company.pk,
        company=company,
        request=request,
    )
    return company


def suspend_company(*, company, actor, reason: str = "", request=None):
    """Suspend an ACTIVE company."""
    from apps.companies.models import Company

    if company.status != Company.Status.ACTIVE:
        raise ValueError(f"Cannot suspend company in '{company.status}' status.")

    company.status = Company.Status.SUSPENDED
    company.suspended_at = timezone.now()
    company.save(update_fields=["status", "suspended_at", "updated_at"])

    log_audit_event(
        action="company.suspended",
        category="company",
        actor=actor,
        target_type="Company",
        target_id=company.pk,
        company=company,
        request=request,
        metadata={"reason": reason},
    )
    return company


def reactivate_company(*, company, actor, request=None):
    """Reactivate a SUSPENDED company back to ACTIVE."""
    from apps.companies.models import Company

    if company.status != Company.Status.SUSPENDED:
        raise ValueError(f"Cannot reactivate company in '{company.status}' status.")

    company.status = Company.Status.ACTIVE
    company.suspended_at = None
    company.save(update_fields=["status", "suspended_at", "updated_at"])

    log_audit_event(
        action="company.reactivated",
        category="company",
        actor=actor,
        target_type="Company",
        target_id=company.pk,
        company=company,
        request=request,
    )
    return company


def disable_company(*, company, actor, reason: str = "", request=None):
    """Permanently disable a company (ACTIVE or SUSPENDED → DISABLED)."""
    from apps.companies.models import Company

    if company.status == Company.Status.DISABLED:
        raise ValueError("Company is already disabled.")
    if company.status == Company.Status.DRAFT:
        raise ValueError("Cannot disable a DRAFT company. Delete it instead.")

    company.status = Company.Status.DISABLED
    company.disabled_at = timezone.now()
    company.save(update_fields=["status", "disabled_at", "updated_at"])

    log_audit_event(
        action="company.disabled",
        category="company",
        actor=actor,
        target_type="Company",
        target_id=company.pk,
        company=company,
        request=request,
        metadata={"reason": reason},
    )
    return company


# ===================================================================
# Invitation lifecycle
# ===================================================================

def create_invitation(
    *,
    email: str,
    company,
    role: Role,
    invited_by,
    metadata: Optional[dict] = None,
    request=None,
) -> tuple:
    """
    Create a new invitation. Returns (invitation, raw_token).
    The raw_token must be sent once via email; only the hash is stored.
    """
    email = email.lower().strip()

    # Check for existing active user with this email
    if User.objects.filter(email=email, company=company, status=User.Status.ACTIVE).exists():
        raise ValueError(f"An active user with email {email} already exists in this company.")

    # Cancel any previous pending invitations for the same email+company
    UserInvitation.objects.filter(
        email=email,
        company=company,
        status=UserInvitation.Status.PENDING,
    ).update(
        status=UserInvitation.Status.CANCELLED,
        cancelled_at=timezone.now(),
    )

    raw_token, token_hash = UserInvitation.generate_token()
    expiry_hours = getattr(settings, "INVITATION_EXPIRY_HOURS", 72)

    invitation = UserInvitation.objects.create(
        email=email,
        company=company,
        role=role,
        invited_by=invited_by,
        token_hash=token_hash,
        expires_at=timezone.now() + timedelta(hours=expiry_hours),
        metadata=metadata or {},
    )

    log_audit_event(
        action="invitation.created",
        category="user",
        actor=invited_by,
        target_type="UserInvitation",
        target_id=invitation.pk,
        company=company,
        request=request,
        metadata={"email": email, "role": role.code},
    )

    return invitation, raw_token


def accept_invitation(
    *,
    raw_token: str,
    first_name: str,
    last_name: str,
    password: str,
    request=None,
):
    """
    Accept an invitation by token. Creates the user, assigns role, and
    activates the company if it's still in DRAFT.
    Returns the created User.
    """
    token_hash = UserInvitation.hash_token(raw_token)

    try:
        invitation = UserInvitation.objects.select_related(
            "company", "role"
        ).get(token_hash=token_hash)
    except UserInvitation.DoesNotExist:
        raise ValueError("Invalid invitation token.")

    if invitation.status != UserInvitation.Status.PENDING:
        raise ValueError(f"This invitation has already been {invitation.status}.")

    if invitation.is_expired:
        invitation.status = UserInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        raise ValueError("This invitation has expired.")

    with transaction.atomic():
        # Create user — guard against duplicate email
        from django.db import IntegrityError
        try:
            user = User.objects.create_user(
                email=invitation.email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                company=invitation.company,
                user_scope=User.Scope.COMPANY,
                status=User.Status.ACTIVE,
                role=invitation.role,
            )
        except IntegrityError:
            raise ValueError(
                "An account with this email address already exists."
            )

        # Mark invitation as accepted
        invitation.status = UserInvitation.Status.ACCEPTED
        invitation.accepted_at = timezone.now()
        invitation.accepted_user = user
        invitation.save(update_fields=[
            "status", "accepted_at", "accepted_user", "updated_at",
        ])

        # If company is still DRAFT, activate it (first admin accepted)
        from apps.companies.models import Company
        if invitation.company.status == Company.Status.DRAFT:
            activate_company(
                company=invitation.company,
                actor=user,
                request=request,
            )

        log_audit_event(
            action="invitation.accepted",
            category="user",
            actor=user,
            target_type="UserInvitation",
            target_id=invitation.pk,
            company=invitation.company,
            request=request,
            metadata={
                "email": invitation.email,
                "role": invitation.role.code if invitation.role else None,
            },
        )

    return user


def resend_invitation(*, invitation, actor, request=None):
    """
    Resend a pending invitation — generates a new token and extends expiry.
    Returns (invitation, raw_token).
    """
    if invitation.status != UserInvitation.Status.PENDING:
        raise ValueError(f"Cannot resend invitation with status '{invitation.status}'.")

    raw_token, token_hash = UserInvitation.generate_token()
    expiry_hours = getattr(settings, "INVITATION_EXPIRY_HOURS", 72)

    invitation.token_hash = token_hash
    invitation.expires_at = timezone.now() + timedelta(hours=expiry_hours)
    invitation.save(update_fields=["token_hash", "expires_at", "updated_at"])

    log_audit_event(
        action="invitation.resent",
        category="user",
        actor=actor,
        target_type="UserInvitation",
        target_id=invitation.pk,
        company=invitation.company,
        request=request,
        metadata={"email": invitation.email},
    )

    return invitation, raw_token


def revoke_invitation(*, invitation, actor, request=None):
    """Revoke a pending invitation."""
    if invitation.status != UserInvitation.Status.PENDING:
        raise ValueError(f"Cannot revoke invitation with status '{invitation.status}'.")

    invitation.status = UserInvitation.Status.REVOKED
    invitation.cancelled_at = timezone.now()
    invitation.save(update_fields=["status", "cancelled_at", "updated_at"])

    log_audit_event(
        action="invitation.revoked",
        category="user",
        actor=actor,
        target_type="UserInvitation",
        target_id=invitation.pk,
        company=invitation.company,
        request=request,
        metadata={"email": invitation.email},
    )

    return invitation


def expire_stale_invitations_bulk():
    """Mark all overdue PENDING invitations as EXPIRED. Called by Celery beat."""
    count = UserInvitation.objects.filter(
        status=UserInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(status=UserInvitation.Status.EXPIRED)

    if count:
        logger.info("Expired %d stale invitations.", count)
    return count


# ===================================================================
# User lifecycle & role management
# ===================================================================

def assign_role(*, user, role: Role, actor, request=None):
    """Assign a role to a user. Enforces last-admin protection."""
    old_role = user.role

    # Last-admin guard: prevent demoting the sole company_admin
    if (
        user.company
        and old_role
        and old_role.code == "company_admin"
        and role.code != "company_admin"
    ):
        active_admin_count = User.objects.filter(
            company=user.company,
            role__code="company_admin",
            status=User.Status.ACTIVE,
        ).count()
        if active_admin_count <= 1:
            raise ValueError(
                "Cannot demote the last active Company Admin. "
                "Assign another admin first."
            )

    user.role = role
    user.save(update_fields=["role", "updated_at"])

    log_audit_event(
        action="user.role.changed",
        category="user",
        actor=actor,
        target_type="User",
        target_id=user.pk,
        company=user.company,
        request=request,
        metadata={
            "email": user.email,
            "old_role": old_role.code if old_role else None,
            "new_role": role.code,
        },
    )
    return user


def disable_user(*, user, actor, reason: str = "", request=None):
    """
    Disable a user. Enforces last-admin protection.
    """
    if user.status == User.Status.DISABLED:
        raise ValueError("User is already disabled.")

    # Last-admin guard for company admins
    if user.company and user.role and user.role.code == "company_admin":
        active_admin_count = User.objects.filter(
            company=user.company,
            role__code="company_admin",
            status=User.Status.ACTIVE,
        ).count()
        if active_admin_count <= 1:
            raise ValueError(
                "Cannot disable the last active Company Admin. "
                "Assign another admin first."
            )

    user.status = User.Status.DISABLED
    user.is_active = False
    user.disabled_at = timezone.now()
    user.disabled_by = actor
    user.save(update_fields=[
        "status", "is_active", "disabled_at", "disabled_by", "updated_at",
    ])

    log_audit_event(
        action="user.disabled",
        category="user",
        actor=actor,
        target_type="User",
        target_id=user.pk,
        company=user.company,
        request=request,
        metadata={"email": user.email, "reason": reason},
    )
    return user


def reenable_user(*, user, actor, request=None):
    """Re-enable a disabled user."""
    if user.status != User.Status.DISABLED:
        raise ValueError(f"User is not disabled (status={user.status}).")

    user.status = User.Status.ACTIVE
    user.is_active = True
    user.disabled_at = None
    user.disabled_by = None
    user.save(update_fields=[
        "status", "is_active", "disabled_at", "disabled_by", "updated_at",
    ])

    log_audit_event(
        action="user.reenabled",
        category="user",
        actor=actor,
        target_type="User",
        target_id=user.pk,
        company=user.company,
        request=request,
        metadata={"email": user.email},
    )
    return user
