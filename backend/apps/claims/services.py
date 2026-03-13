"""
Service layer for the Claims & Reimbursements app.

Business rules live here — views and serializers delegate to these functions.
Every mutation is wrapped in ``transaction.atomic()`` and emits an audit event.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone as tz

from apps.common.audit import log_audit_event
from apps.payroll.models import PayPeriodStatus, VariableInput, InputSource

from .models import (
    Claim,
    ClaimAction,
    ClaimActionLog,
    ClaimAttachment,
    ClaimStatus,
    ClaimType,
    CLAIM_TRANSITIONS,
)
from .validators import (
    validate_approved_amount,
    validate_claim_attachment,
    validate_claim_type_limit,
    validate_claimed_amount,
)


# ====================================================================
#  Exceptions
# ====================================================================

class ClaimTransitionError(Exception):
    """Raised when a claim status transition is not allowed."""


class PayPeriodNotOpenError(Exception):
    """Raised when a pay period is not OPEN for claim mapping."""


# ====================================================================
#  Internal helpers
# ====================================================================

def _log_action(
    claim, action, *, actor=None, from_status="", to_status="",
    notes="", metadata=None,
):
    ClaimActionLog.objects.create(
        company=claim.company,
        claim=claim,
        action=action,
        actor=actor,
        from_status=from_status,
        to_status=to_status,
        notes=notes,
        metadata=metadata or {},
    )


def _assert_transition(claim, target_status):
    if not claim.can_transition_to(target_status):
        allowed = CLAIM_TRANSITIONS.get(claim.status, set())
        raise ClaimTransitionError(
            f"Cannot move claim from '{claim.status}' to '{target_status}'. "
            f"Allowed transitions: {allowed or 'none'}."
        )


def _assert_period_open(pay_period):
    if pay_period.status != PayPeriodStatus.OPEN:
        raise PayPeriodNotOpenError(
            f"Pay period {pay_period} is '{pay_period.status}', "
            "not 'open'. Cannot map claim to a non-open period."
        )


# ====================================================================
#  ClaimType services
# ====================================================================

def create_claim_type(*, company, data, actor=None, request=None):
    """Create a new ClaimType for the company."""
    with transaction.atomic():
        claim_type = ClaimType.objects.create(
            company=company,
            created_by=actor,
            updated_by=actor,
            **data,
        )
        log_audit_event(
            action="claim_type.created",
            category="claims",
            actor=actor,
            target_type="ClaimType",
            target_id=str(claim_type.pk),
            company=company,
            request=request,
            metadata={"code": claim_type.code, "name": claim_type.name},
        )
    return claim_type


def update_claim_type(*, instance, data, actor=None, request=None):
    """Update an existing ClaimType."""
    with transaction.atomic():
        for attr, value in data.items():
            setattr(instance, attr, value)
        instance.updated_by = actor
        instance.save()
        log_audit_event(
            action="claim_type.updated",
            category="claims",
            actor=actor,
            target_type="ClaimType",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
            metadata={"fields": list(data.keys())},
        )
    return instance


def deactivate_claim_type(*, instance, actor=None, request=None):
    """Soft-deactivate a ClaimType."""
    with transaction.atomic():
        instance.is_active = False
        instance.updated_by = actor
        instance.save(update_fields=["is_active", "updated_by", "updated_at"])
        log_audit_event(
            action="claim_type.deactivated",
            category="claims",
            actor=actor,
            target_type="ClaimType",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
        )
    return instance


# ====================================================================
#  Claim submission services
# ====================================================================

def create_claim_draft(*, company, employee, data, actor=None, request=None):
    """Create a draft claim for an employee."""
    claim_type = data.pop("claim_type")

    if not claim_type.is_active:
        raise ValidationError("Cannot create a claim with an inactive claim type.")
    if claim_type.company_id != company.pk:
        raise ValidationError("Claim type does not belong to this company.")

    validate_claimed_amount(data.get("claimed_amount", 0))
    validate_claim_type_limit(claim_type, data.get("claimed_amount", 0))

    with transaction.atomic():
        claim = Claim.objects.create(
            company=company,
            employee=employee,
            claim_type=claim_type,
            status=ClaimStatus.DRAFT,
            created_by=actor,
            updated_by=actor,
            **data,
        )
        _log_action(
            claim, ClaimAction.CREATED,
            actor=actor, to_status=ClaimStatus.DRAFT,
        )
        log_audit_event(
            action="claim.created",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(claim.pk),
            company=company,
            request=request,
            metadata={"title": claim.title, "amount": str(claim.claimed_amount)},
        )
    return claim


def update_claim_draft(*, instance, data, actor=None, request=None):
    """Update a draft claim. Only drafts are editable by the employee."""
    if not instance.is_editable:
        raise ClaimTransitionError(
            "Claim can only be edited in DRAFT status."
        )

    claim_type = data.pop("claim_type", None)
    if claim_type is not None:
        if not claim_type.is_active:
            raise ValidationError(
                "Cannot assign an inactive claim type."
            )
        if claim_type.company_id != instance.company_id:
            raise ValidationError(
                "Claim type does not belong to this company."
            )
        instance.claim_type = claim_type

    amount = data.get("claimed_amount", instance.claimed_amount)
    validate_claimed_amount(amount)
    validate_claim_type_limit(instance.claim_type, amount)

    with transaction.atomic():
        for attr, value in data.items():
            setattr(instance, attr, value)
        instance.updated_by = actor
        instance.save()
        _log_action(
            instance, ClaimAction.UPDATED,
            actor=actor,
            notes="Draft updated",
        )
        log_audit_event(
            action="claim.updated",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
            metadata={"fields": list(data.keys())},
        )
    return instance


def submit_claim(*, instance, actor=None, request=None):
    """Submit a draft claim for approval."""
    _assert_transition(instance, ClaimStatus.SUBMITTED)

    # If receipt is required, at least one attachment must exist
    if instance.claim_type.requires_receipt:
        if not instance.attachments.exists():
            raise ValidationError(
                "At least one receipt attachment is required before submission."
            )

    old_status = instance.status
    with transaction.atomic():
        instance.status = ClaimStatus.SUBMITTED
        instance.submitted_at = tz.now()
        instance.updated_by = actor
        instance.save(update_fields=[
            "status", "submitted_at", "updated_by", "updated_at",
        ])
        _log_action(
            instance, ClaimAction.SUBMITTED,
            actor=actor,
            from_status=old_status,
            to_status=ClaimStatus.SUBMITTED,
        )
        log_audit_event(
            action="claim.submitted",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
        )
    return instance


def cancel_claim(*, instance, actor=None, request=None, notes=""):
    """Cancel a claim. Allowed from DRAFT, SUBMITTED, or APPROVED."""
    _assert_transition(instance, ClaimStatus.CANCELLED)

    old_status = instance.status
    with transaction.atomic():
        instance.status = ClaimStatus.CANCELLED
        instance.updated_by = actor
        instance.save(update_fields=["status", "updated_by", "updated_at"])
        _log_action(
            instance, ClaimAction.CANCELLED,
            actor=actor,
            from_status=old_status,
            to_status=ClaimStatus.CANCELLED,
            notes=notes,
        )
        log_audit_event(
            action="claim.cancelled",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
        )
    return instance


# ====================================================================
#  Claim approval services
# ====================================================================

def approve_claim(
    *, instance, approved_amount, actor=None, request=None,
    notes="", pay_period=None,
):
    """
    Approve a claim. Optionally assign a pay period and map to payroll
    in one step.
    """
    _assert_transition(instance, ClaimStatus.APPROVED)
    validate_approved_amount(approved_amount, instance.claimed_amount)

    old_status = instance.status
    with transaction.atomic():
        instance.status = ClaimStatus.APPROVED
        instance.approved_amount = approved_amount
        instance.reviewed_at = tz.now()
        instance.reviewed_by = actor
        instance.approval_notes = notes
        instance.updated_by = actor

        update_fields = [
            "status", "approved_amount", "reviewed_at",
            "reviewed_by", "approval_notes", "updated_by", "updated_at",
        ]

        if pay_period is not None:
            _assert_period_open(pay_period)
            instance.pay_period = pay_period
            update_fields.append("pay_period")

        instance.save(update_fields=update_fields)

        _log_action(
            instance, ClaimAction.APPROVED,
            actor=actor,
            from_status=old_status,
            to_status=ClaimStatus.APPROVED,
            notes=notes,
            metadata={
                "approved_amount": str(approved_amount),
                "pay_period_id": str(pay_period.pk) if pay_period else None,
            },
        )
        log_audit_event(
            action="claim.approved",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
            metadata={"approved_amount": str(approved_amount)},
        )

        # Auto-map to payroll if pay period was provided and payout component
        # is configured on the claim type.
        if pay_period and instance.claim_type.payout_component_id:
            _map_claim_to_variable_input(instance, actor=actor, request=request)

    return instance


def reject_claim(*, instance, reason, actor=None, request=None):
    """Reject a submitted / under-review claim."""
    _assert_transition(instance, ClaimStatus.REJECTED)

    old_status = instance.status
    with transaction.atomic():
        instance.status = ClaimStatus.REJECTED
        instance.reviewed_at = tz.now()
        instance.reviewed_by = actor
        instance.rejection_reason = reason
        instance.updated_by = actor
        instance.save(update_fields=[
            "status", "reviewed_at", "reviewed_by",
            "rejection_reason", "updated_by", "updated_at",
        ])
        _log_action(
            instance, ClaimAction.REJECTED,
            actor=actor,
            from_status=old_status,
            to_status=ClaimStatus.REJECTED,
            notes=reason,
        )
        log_audit_event(
            action="claim.rejected",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
            metadata={"reason": reason},
        )
    return instance


# ====================================================================
#  Payroll mapping services
# ====================================================================

def assign_pay_period(*, instance, pay_period, actor=None, request=None):
    """
    Assign (or reassign) a pay period to an approved claim.
    Period must be OPEN.
    """
    if instance.status not in (ClaimStatus.APPROVED,):
        raise ClaimTransitionError(
            "Pay period can only be assigned to an APPROVED claim."
        )
    _assert_period_open(pay_period)

    with transaction.atomic():
        instance.pay_period = pay_period
        instance.updated_by = actor
        instance.save(update_fields=["pay_period", "updated_by", "updated_at"])
        _log_action(
            instance, ClaimAction.PAY_PERIOD_ASSIGNED,
            actor=actor,
            notes=f"Pay period {pay_period.pk} assigned",
            metadata={"pay_period_id": str(pay_period.pk)},
        )
        log_audit_event(
            action="claim.pay_period_assigned",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
        )
    return instance


def map_claim_to_variable_input(*, instance, actor=None, request=None):
    """
    Public entry-point for creating a VariableInput from an approved claim.
    Pre-conditions: claim must be APPROVED with a pay_period and payout_component.
    """
    if instance.status != ClaimStatus.APPROVED:
        raise ClaimTransitionError(
            "Only APPROVED claims can be mapped to payroll."
        )
    if not instance.pay_period_id:
        raise ValidationError("Claim has no pay period assigned.")
    if not instance.claim_type.payout_component_id:
        raise ValidationError(
            "Claim type has no payout component configured."
        )
    _assert_period_open(instance.pay_period)

    with transaction.atomic():
        _map_claim_to_variable_input(instance, actor=actor, request=request)
    return instance


def _map_claim_to_variable_input(claim, *, actor=None, request=None):
    """
    Internal helper — create or update a VariableInput row for the claim.
    Must be called inside a transaction.
    """
    vi, created = VariableInput.objects.update_or_create(
        company=claim.company,
        pay_period=claim.pay_period,
        employee=claim.employee,
        component=claim.claim_type.payout_component,
        defaults={
            "amount": claim.approved_amount,
            "input_type": VariableInput.InputType.EARNING,
            "description": f"Claim #{claim.pk}: {claim.title}",
            "source": InputSource.MANUAL,
            "created_by": actor,
            "updated_by": actor,
        },
    )
    claim.variable_input = vi
    claim.save(update_fields=["variable_input", "updated_at"])

    _log_action(
        claim, ClaimAction.MAPPED_TO_PAYROLL,
        actor=actor,
        notes=f"Variable input {'created' if created else 'updated'}: {vi.pk}",
        metadata={"variable_input_id": str(vi.pk), "created": created},
    )
    log_audit_event(
        action="claim.mapped_to_payroll",
        category="claims",
        actor=actor,
        target_type="Claim",
        target_id=str(claim.pk),
        company=claim.company,
        request=request,
        metadata={"variable_input_id": str(vi.pk)},
    )


def mark_claim_paid(*, instance, actor=None, request=None):
    """
    Mark an approved claim as PAID after payroll finalisation.
    """
    _assert_transition(instance, ClaimStatus.PAID)

    old_status = instance.status
    with transaction.atomic():
        instance.status = ClaimStatus.PAID
        instance.paid_at = tz.now()
        instance.updated_by = actor
        instance.save(update_fields=[
            "status", "paid_at", "updated_by", "updated_at",
        ])
        _log_action(
            instance, ClaimAction.MARKED_PAID,
            actor=actor,
            from_status=old_status,
            to_status=ClaimStatus.PAID,
        )
        log_audit_event(
            action="claim.marked_paid",
            category="claims",
            actor=actor,
            target_type="Claim",
            target_id=str(instance.pk),
            company=instance.company,
            request=request,
        )
    return instance


# ====================================================================
#  Attachment services
# ====================================================================

def upload_claim_attachment(
    *, claim, file, actor=None, request=None, notes="",
):
    """
    Upload a receipt/proof to a claim.
    Only allowed while the claim is in an editable status (DRAFT).
    """
    if not claim.is_editable:
        raise ClaimTransitionError(
            "Attachments can only be uploaded while the claim is in DRAFT."
        )

    validate_claim_attachment(file)

    with transaction.atomic():
        attachment = ClaimAttachment.objects.create(
            company=claim.company,
            claim=claim,
            file=file,
            original_filename=file.name,
            content_type=getattr(file, "content_type", ""),
            file_size=file.size,
            notes=notes,
            uploaded_by=actor,
        )
        _log_action(
            claim, ClaimAction.ATTACHMENT_UPLOADED,
            actor=actor,
            notes=f"File: {file.name}",
            metadata={
                "attachment_id": str(attachment.pk),
                "filename": file.name,
            },
        )
        log_audit_event(
            action="claim.attachment_uploaded",
            category="claims",
            actor=actor,
            target_type="ClaimAttachment",
            target_id=str(attachment.pk),
            company=claim.company,
            request=request,
            metadata={"filename": file.name, "claim_id": str(claim.pk)},
        )
    return attachment


def delete_claim_attachment(*, attachment, actor=None, request=None):
    """
    Delete a claim attachment. Only allowed while claim is DRAFT.
    """
    claim = attachment.claim
    if not claim.is_editable:
        raise ClaimTransitionError(
            "Attachments can only be deleted while the claim is in DRAFT."
        )

    attachment_id = str(attachment.pk)
    filename = attachment.original_filename

    with transaction.atomic():
        attachment.file.delete(save=False)
        attachment.delete()
        _log_action(
            claim, ClaimAction.ATTACHMENT_DELETED,
            actor=actor,
            notes=f"Deleted: {filename}",
            metadata={"attachment_id": attachment_id, "filename": filename},
        )
        log_audit_event(
            action="claim.attachment_deleted",
            category="claims",
            actor=actor,
            target_type="ClaimAttachment",
            target_id=attachment_id,
            company=claim.company,
            request=request,
            metadata={"filename": filename, "claim_id": str(claim.pk)},
        )
