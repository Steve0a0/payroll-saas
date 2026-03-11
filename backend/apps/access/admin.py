"""Admin registration for access models."""
from django.contrib import admin
from apps.access.models import Role, Permission, RolePermission, UserInvitation


class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    extra = 1
    autocomplete_fields = ["permission"]


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "scope"]
    list_filter = ["scope"]
    search_fields = ["code", "name"]
    ordering = ["scope", "code"]


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "scope", "is_system_role"]
    list_filter = ["scope", "is_system_role"]
    search_fields = ["code", "name"]
    ordering = ["scope", "code"]
    inlines = [RolePermissionInline]


@admin.register(UserInvitation)
class UserInvitationAdmin(admin.ModelAdmin):
    list_display = ["email", "company", "role", "status", "expires_at", "created_at"]
    list_filter = ["status", "company"]
    search_fields = ["email"]
    readonly_fields = ["token_hash", "accepted_at", "accepted_user", "cancelled_at"]
    ordering = ["-created_at"]
