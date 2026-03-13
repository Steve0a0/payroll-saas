"""
DRF serializers for the Claims & Reimbursements app.
"""
from rest_framework import serializers

from apps.payroll.models import PayPeriod

from .models import (
    Claim,
    ClaimActionLog,
    ClaimAttachment,
    ClaimType,
)
from .validators import validate_claim_attachment


# ====================================================================
#  Helper
# ====================================================================

def _get_company(serializer):
    request = serializer.context.get("request")
    if request and hasattr(request.user, "company"):
        return request.user.company
    return None


# ====================================================================
#  ClaimType serializers
# ====================================================================

class ClaimTypeListSerializer(serializers.ModelSerializer):
    payout_component_name = serializers.CharField(
        source="payout_component.name", read_only=True, default=None,
    )

    class Meta:
        model = ClaimType
        fields = [
            "id", "code", "name", "description", "taxability",
            "max_amount_per_claim", "max_amount_per_month",
            "requires_receipt", "requires_approval",
            "payout_component", "payout_component_name",
            "is_active", "created_at", "updated_at",
        ]
        read_only_fields = fields


class ClaimTypeDetailSerializer(ClaimTypeListSerializer):
    class Meta(ClaimTypeListSerializer.Meta):
        pass


class ClaimTypeWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClaimType
        fields = [
            "code", "name", "description", "taxability",
            "max_amount_per_claim", "max_amount_per_month",
            "requires_receipt", "requires_approval",
            "payout_component", "is_active",
        ]

    def validate_payout_component(self, value):
        if value is None:
            return value
        company = _get_company(self)
        if company and value.company_id != company.pk:
            raise serializers.ValidationError(
                "Payout component does not belong to your company."
            )
        return value

    def validate_code(self, value):
        company = _get_company(self)
        qs = ClaimType.objects.filter(company=company, code=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                f"Claim type code '{value}' already exists in your company."
            )
        return value


# ====================================================================
#  Claim serializers
# ====================================================================

class ClaimListSerializer(serializers.ModelSerializer):
    claim_type_name = serializers.CharField(
        source="claim_type.name", read_only=True,
    )
    employee_name = serializers.SerializerMethodField()
    attachment_count = serializers.SerializerMethodField()

    class Meta:
        model = Claim
        fields = [
            "id", "title", "claim_date", "claimed_amount",
            "approved_amount", "currency", "status",
            "claim_type", "claim_type_name",
            "employee", "employee_name",
            "pay_period", "attachment_count",
            "submitted_at", "reviewed_at",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, obj):
        emp = obj.employee
        return f"{emp.first_name} {emp.last_name}".strip() or emp.employee_id

    def get_attachment_count(self, obj):
        return obj.attachments.count()


class ClaimDetailSerializer(ClaimListSerializer):
    claim_type_detail = ClaimTypeListSerializer(
        source="claim_type", read_only=True,
    )
    reviewed_by_email = serializers.EmailField(
        source="reviewed_by.email", read_only=True, default=None,
    )
    action_logs = serializers.SerializerMethodField()

    class Meta(ClaimListSerializer.Meta):
        fields = ClaimListSerializer.Meta.fields + [
            "description", "approval_notes", "rejection_reason",
            "claim_type_detail", "reviewed_by", "reviewed_by_email",
            "variable_input", "paid_at",
            "action_logs",
        ]
        read_only_fields = fields

    def get_action_logs(self, obj):
        logs = obj.action_logs.order_by("-created_at")[:20]
        return ClaimActionLogSerializer(logs, many=True).data


class ClaimCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Claim
        fields = [
            "claim_type", "claim_date", "title",
            "description", "claimed_amount", "currency",
        ]

    def validate_claim_type(self, value):
        company = _get_company(self)
        if company and value.company_id != company.pk:
            raise serializers.ValidationError(
                "Claim type does not belong to your company."
            )
        if not value.is_active:
            raise serializers.ValidationError(
                "This claim type is inactive."
            )
        return value

    def validate_claimed_amount(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError(
                "Claimed amount must be greater than zero."
            )
        return value


class ClaimUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Claim
        fields = [
            "claim_type", "claim_date", "title",
            "description", "claimed_amount", "currency",
        ]

    def validate_claim_type(self, value):
        company = _get_company(self)
        if company and value.company_id != company.pk:
            raise serializers.ValidationError(
                "Claim type does not belong to your company."
            )
        if not value.is_active:
            raise serializers.ValidationError(
                "This claim type is inactive."
            )
        return value

    def validate_claimed_amount(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError(
                "Claimed amount must be greater than zero."
            )
        return value


class ClaimApproveSerializer(serializers.Serializer):
    approved_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2,
    )
    notes = serializers.CharField(required=False, default="", allow_blank=True)
    pay_period = serializers.PrimaryKeyRelatedField(
        queryset=PayPeriod.objects.all(),
        required=False, allow_null=True,
    )

    def validate_pay_period(self, value):
        if value is None:
            return value
        company = _get_company(self)
        if company and value.company_id != company.pk:
            raise serializers.ValidationError(
                "Pay period does not belong to your company."
            )
        return value


class ClaimRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=1)


class ClaimCancelSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, default="", allow_blank=True)


class ClaimAssignPayPeriodSerializer(serializers.Serializer):
    pay_period = serializers.PrimaryKeyRelatedField(
        queryset=PayPeriod.objects.all(),
    )

    def validate_pay_period(self, value):
        company = _get_company(self)
        if company and value.company_id != company.pk:
            raise serializers.ValidationError(
                "Pay period does not belong to your company."
            )
        return value


# ====================================================================
#  Attachment serializers
# ====================================================================

class ClaimAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClaimAttachment
        fields = [
            "id", "original_filename", "content_type",
            "file_size", "notes", "uploaded_by", "created_at",
        ]
        read_only_fields = fields


class ClaimAttachmentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    notes = serializers.CharField(required=False, default="", allow_blank=True)

    def validate_file(self, value):
        validate_claim_attachment(value)
        return value


# ====================================================================
#  Action log serializer
# ====================================================================

class ClaimActionLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(
        source="actor.email", read_only=True, default=None,
    )

    class Meta:
        model = ClaimActionLog
        fields = [
            "id", "action", "actor", "actor_email",
            "from_status", "to_status", "notes",
            "metadata", "created_at",
        ]
        read_only_fields = fields
