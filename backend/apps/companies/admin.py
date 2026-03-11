"""
Admin configuration for companies app.
"""
from django.contrib import admin

from apps.companies.models import Company, CompanySettings


class CompanySettingsInline(admin.StackedInline):
    model = CompanySettings
    can_delete = False
    verbose_name_plural = "Settings"


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "legal_name", "country_code", "currency", "status", "created_at")
    list_filter = ("status", "country_code", "currency")
    search_fields = ("name", "legal_name", "subdomain")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [CompanySettingsInline]


@admin.register(CompanySettings)
class CompanySettingsAdmin(admin.ModelAdmin):
    list_display = ("company", "payroll_frequency", "pay_day", "overtime_multiplier")
    list_filter = ("payroll_frequency",)
    readonly_fields = ("id", "created_at", "updated_at")
