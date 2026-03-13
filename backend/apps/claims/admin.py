"""
Django admin registration for the Claims & Reimbursements app.
"""
from django.contrib import admin

from .models import Claim, ClaimActionLog, ClaimAttachment, ClaimType


class ClaimAttachmentInline(admin.TabularInline):
    model = ClaimAttachment
    extra = 0
    readonly_fields = (
        "id", "original_filename", "content_type",
        "file_size", "uploaded_by", "created_at",
    )


class ClaimActionLogInline(admin.TabularInline):
    model = ClaimActionLog
    extra = 0
    readonly_fields = (
        "action", "actor", "from_status", "to_status",
        "notes", "metadata", "created_at",
    )
    ordering = ("-created_at",)


@admin.register(ClaimType)
class ClaimTypeAdmin(admin.ModelAdmin):
    list_display = (
        "code", "name", "company", "taxability",
        "requires_receipt", "requires_approval",
        "is_active", "created_at",
    )
    list_filter = ("taxability", "is_active", "requires_receipt", "company")
    search_fields = ("code", "name")
    raw_id_fields = ("company", "payout_component", "created_by", "updated_by")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = (
        "id", "title", "employee", "claim_type", "company",
        "status", "claimed_amount", "approved_amount",
        "submitted_at", "reviewed_at", "created_at",
    )
    list_filter = ("status", "company", "claim_type")
    search_fields = ("title", "employee__employee_id", "employee__first_name")
    raw_id_fields = (
        "company", "employee", "claim_type", "reviewed_by",
        "pay_period", "variable_input", "created_by", "updated_by",
    )
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [ClaimAttachmentInline, ClaimActionLogInline]


@admin.register(ClaimAttachment)
class ClaimAttachmentAdmin(admin.ModelAdmin):
    list_display = (
        "id", "claim", "original_filename",
        "content_type", "file_size", "uploaded_by", "created_at",
    )
    list_filter = ("company",)
    search_fields = ("original_filename",)
    raw_id_fields = ("company", "claim", "uploaded_by")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ClaimActionLog)
class ClaimActionLogAdmin(admin.ModelAdmin):
    list_display = (
        "id", "claim", "action", "actor",
        "from_status", "to_status", "created_at",
    )
    list_filter = ("action", "company")
    search_fields = ("claim__title",)
    raw_id_fields = ("company", "claim", "actor")
    readonly_fields = (
        "id", "company", "claim", "action", "actor",
        "from_status", "to_status", "notes", "metadata", "created_at",
    )
