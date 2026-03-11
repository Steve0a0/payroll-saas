from django.contrib import admin

from .models import PayPeriod, PayrollCalendar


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
