from django.contrib import admin

from .models import (
    AttendanceInput,
    PayPeriod,
    PayrollCalendar,
    UploadBatch,
    UploadRowError,
    VariableInput,
)


class PayPeriodInline(admin.TabularInline):
    model = PayPeriod
    extra = 0
    fields = (
        "month",
        "period_start",
        "period_end",
        "calendar_days",
        "working_days",
        "status",
        "locked_at",
        "closed_at",
    )
    readonly_fields = ("locked_at", "closed_at")
    ordering = ("fy_start_year", "month")


@admin.register(PayrollCalendar)
class PayrollCalendarAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "company",
        "period_type",
        "pay_day",
        "cutoff_day",
        "is_default",
        "is_active",
    )
    list_filter = ("company", "period_type", "is_active", "is_default")
    search_fields = ("name", "code")
    raw_id_fields = ("company", "created_by")
    inlines = [PayPeriodInline]


@admin.register(PayPeriod)
class PayPeriodAdmin(admin.ModelAdmin):
    list_display = (
        "calendar",
        "financial_year_label",
        "month",
        "period_start",
        "period_end",
        "status",
        "locked_at",
        "closed_at",
    )
    list_filter = ("company", "calendar", "status", "fy_start_year")
    search_fields = ("financial_year_label",)
    raw_id_fields = ("company", "calendar", "locked_by", "closed_by")
    readonly_fields = ("locked_at", "locked_by", "closed_at", "closed_by")


# ------------------------------------------------------------------ Attendance


@admin.register(AttendanceInput)
class AttendanceInputAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "pay_period",
        "paid_days",
        "lop_days",
        "overtime_hours",
        "shift_allowance_amount",
        "source",
        "created_at",
    )
    list_filter = ("company", "pay_period", "source")
    search_fields = ("employee__employee_id", "employee__first_name")
    raw_id_fields = (
        "company", "pay_period", "employee",
        "uploaded_batch", "created_by", "updated_by",
    )
    readonly_fields = ("created_at", "updated_at")


# ------------------------------------------------------------------ Variable Input


@admin.register(VariableInput)
class VariableInputAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "pay_period",
        "component",
        "amount",
        "input_type",
        "source",
        "created_at",
    )
    list_filter = ("company", "pay_period", "source", "input_type")
    search_fields = (
        "employee__employee_id",
        "employee__first_name",
        "component__code",
    )
    raw_id_fields = (
        "company", "pay_period", "employee", "component",
        "uploaded_batch", "created_by", "updated_by",
    )
    readonly_fields = ("created_at", "updated_at")


# ------------------------------------------------------------------ Upload Batch


class UploadRowErrorInline(admin.TabularInline):
    model = UploadRowError
    extra = 0
    fields = ("row_number", "employee_code", "errors")
    readonly_fields = ("row_number", "employee_code", "errors")
    ordering = ("row_number",)


@admin.register(UploadBatch)
class UploadBatchAdmin(admin.ModelAdmin):
    list_display = (
        "upload_type",
        "status",
        "pay_period",
        "total_rows",
        "success_rows",
        "failed_rows",
        "created_by",
        "created_at",
    )
    list_filter = ("company", "upload_type", "status")
    raw_id_fields = ("company", "pay_period", "created_by")
    readonly_fields = (
        "created_at", "updated_at",
        "total_rows", "success_rows", "failed_rows",
    )
    inlines = [UploadRowErrorInline]


@admin.register(UploadRowError)
class UploadRowErrorAdmin(admin.ModelAdmin):
    list_display = ("batch", "row_number", "employee_code")
    list_filter = ("batch__upload_type",)
    raw_id_fields = ("batch",)
    readonly_fields = ("raw_row", "errors")
