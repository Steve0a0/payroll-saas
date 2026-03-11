"""
Authentication serializers for accounts app.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Extends default JWT serializer to include user info in the response.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # Custom claims
        token["email"] = user.email
        token["scope"] = user.user_scope
        if user.company_id:
            token["company_id"] = str(user.company_id)
        if user.role_id:
            token["role"] = user.role.code
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user

        # Check user is active
        if user.status != User.Status.ACTIVE:
            raise serializers.ValidationError(
                "This account is not active. Please contact your administrator."
            )

        # Check company is not suspended/disabled for company users
        if user.is_company_user and user.company:
            company_status = user.company.status
            if company_status == "suspended":
                raise serializers.ValidationError(
                    "Your company account has been suspended. Please contact support."
                )
            if company_status == "disabled":
                raise serializers.ValidationError(
                    "Your company account has been disabled. Please contact support."
                )

        data["user"] = UserSerializer(user).data
        return data


class UserSerializer(serializers.ModelSerializer):
    """Read-only serializer for user profile data."""

    full_name = serializers.CharField(read_only=True)
    role_code = serializers.CharField(source="role.code", read_only=True, default=None)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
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
            "role_code",
            "role_name",
            "date_joined",
        ]
        read_only_fields = fields


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for password change endpoint."""

    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value

    def validate(self, attrs):
        if attrs["old_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "New password must differ from the current password."}
            )
        return attrs
