from django.contrib import admin

from apps.common.models import AppHeartbeatLog, AuditLog


@admin.register(AppHeartbeatLog)
class AppHeartbeatLogAdmin(admin.ModelAdmin):
    list_display = ("service", "status", "response_time_ms", "created_at")
    list_filter = ("service", "status")
    readonly_fields = ("id", "created_at", "updated_at")
    ordering = ("-created_at",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "category", "actor", "company", "ip_address", "created_at")
    list_filter = ("category", "action")
    search_fields = ("action", "actor__email", "ip_address")
    readonly_fields = (
        "id", "action", "category", "actor", "target_type", "target_id",
        "company", "ip_address", "user_agent", "metadata", "created_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
