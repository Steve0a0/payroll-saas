"""
Serializers for the access app.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.access.models import Permission, Role, RolePermission, UserInvitation
from apps.companies.models import Company, CompanySettings

User = get_user_model()


# ===================================================================
# Role & Permission serializers
# ===================================================================

class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "name", "scope", "description"]
        read_only_fields = fields


class RoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)

    class Meta:
        model = Role
        fields = ["id", "code", "name", "scope", "description", "is_system_role", "permissions"]
        read_only_fields = fields


class RoleListSerializer(serializers.ModelSerializer):
    """Lightweight role serializer without permissions expansion."""

    class Meta:
        model = Role
        fields = ["id", "code", "name", "scope", "is_system_role"]
        read_only_fields = fields


# ===================================================================
# Company serializers
# ===================================================================

class CompanySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySettings
        fields = [
            "payroll_frequency",
            "pay_day",
            "overtime_multiplier",
            "work_hours_per_day",
            "work_days_per_week",
            "default_language",
            "date_format",
            "feature_flags",
        ]


class CompanySerializer(serializers.ModelSerializer):
    settings = CompanySettingsSerializer(read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)

    class Meta:
        model = Company
        fields = [
            "id",
            "name",
            "legal_name",
            "display_name",
            "tax_id",
            "country_code",
            "timezone",
            "currency",
            "status",
            "subdomain",
            "primary_contact_email",
            "primary_contact_name",
            "notes",
            "created_by_email",
            "activated_at",
            "suspended_at",
            "disabled_at",
            "created_at",
            "updated_at",
            "settings",
        ]
        read_only_fields = [
            "id",
            "status",
            "created_by_email",
            "activated_at",
            "suspended_at",
            "disabled_at",
            "created_at",
            "updated_at",
            "settings",
        ]


class CompanyCreateSerializer(serializers.Serializer):
    """Used by platform admins to create a new company."""

    name = serializers.CharField(max_length=255)
    legal_name = serializers.CharField(max_length=255, required=False, default="")
    display_name = serializers.CharField(max_length=255, required=False, default="")
    tax_id = serializers.CharField(max_length=50, required=False, default="")
    country_code = serializers.CharField(max_length=2, required=False, default="US")
    timezone = serializers.CharField(max_length=63, required=False, default="UTC")
    currency = serializers.CharField(max_length=3, required=False, default="USD")
    subdomain = serializers.CharField(max_length=63, required=False, default="", allow_blank=True)
    primary_contact_email = serializers.EmailField(required=False, default="")
    primary_contact_name = serializers.CharField(max_length=255, required=False, default="")
    notes = serializers.CharField(required=False, default="", allow_blank=True)

    # Optional: immediately invite the first admin
    admin_email = serializers.EmailField(required=False)

    def validate_subdomain(self, value):
        if value and Company.objects.filter(subdomain=value).exists():
            raise serializers.ValidationError("This subdomain is already taken.")
        return value


class CompanyUpdateSerializer(serializers.Serializer):
    """Used by platform admins or company admins to update company profile."""

    name = serializers.CharField(max_length=255, required=False)
    legal_name = serializers.CharField(max_length=255, required=False)
    display_name = serializers.CharField(max_length=255, required=False)
    tax_id = serializers.CharField(max_length=50, required=False)
    country_code = serializers.CharField(max_length=2, required=False)
    timezone = serializers.CharField(max_length=63, required=False)
    currency = serializers.CharField(max_length=3, required=False)
    subdomain = serializers.CharField(max_length=63, required=False)
    primary_contact_email = serializers.EmailField(required=False)
    primary_contact_name = serializers.CharField(max_length=255, required=False)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_subdomain(self, value):
        company = self.context.get("company")
        if value and Company.objects.filter(subdomain=value).exclude(pk=company.pk).exists():
            raise serializers.ValidationError("This subdomain is already taken.")
        return value


# ===================================================================
# User serializers
# ===================================================================

class UserListSerializer(serializers.ModelSerializer):
    """Serializer for listing users (company-scoped or platform-scoped)."""

    full_name = serializers.CharField(read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    role_code = serializers.CharField(source="role.code", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "user_scope",
            "status",
            "role_name",
            "role_code",
            "date_joined",
            "disabled_at",
        ]
        read_only_fields = fields


class UserDetailSerializer(serializers.ModelSerializer):
    """Detailed user serializer with role expansion."""

    full_name = serializers.CharField(read_only=True)
    role = RoleListSerializer(read_only=True)
    company_name = serializers.CharField(source="company.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "company",
            "company_name",
            "user_scope",
            "status",
            "role",
            "date_joined",
            "disabled_at",
        ]
        read_only_fields = fields


# ===================================================================
# Invitation serializers
# ===================================================================

class InviteUserSerializer(serializers.Serializer):
    """Serializer for creating invitations."""

    email = serializers.EmailField()
    role_code = serializers.CharField(max_length=100)

    def validate_email(self, value):
        return value.lower().strip()

    def validate_role_code(self, value):
        scope = self.context.get("role_scope", "company")
        if not Role.objects.filter(code=value, scope=scope).exists():
            raise serializers.ValidationError(f"Invalid role code '{value}' for scope '{scope}'.")
        return value


class InvitationSerializer(serializers.ModelSerializer):
    """Read-only serializer for invitation lists."""

    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    role_code = serializers.CharField(source="role.code", read_only=True, default=None)
    invited_by_email = serializers.EmailField(source="invited_by.email", read_only=True, default=None)
    company_name = serializers.CharField(source="company.name", read_only=True, default=None)

    class Meta:
        model = UserInvitation
        fields = [
            "id",
            "email",
            "company",
            "company_name",
            "role_name",
            "role_code",
            "status",
            "invited_by_email",
            "expires_at",
            "accepted_at",
            "cancelled_at",
            "created_at",
        ]
        read_only_fields = fields


class ValidateInvitationSerializer(serializers.Serializer):
    """Validate an invitation token (GET request)."""

    token = serializers.CharField()


class AcceptInvitationSerializer(serializers.Serializer):
    """Accept an invitation and create the user account."""

    token = serializers.CharField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=8, write_only=True)

    def validate_password(self, value):
        validate_password(value)
        return value
