"""
Custom permissions for access-controlled views.
"""
from rest_framework.permissions import BasePermission


class IsActiveUser(BasePermission):
    """User must be authenticated AND have status=active."""

    def has_permission(self, request, view):
        user = request.user
        return (
            user
            and user.is_authenticated
            and getattr(user, "status", None) == "active"
        )


class IsPlatformAdmin(BasePermission):
    """User must be an active platform-scoped user."""

    def has_permission(self, request, view):
        user = request.user
        return (
            user
            and user.is_authenticated
            and getattr(user, "status", None) == "active"
            and getattr(user, "user_scope", None) == "platform"
        )


class IsCompanyAdmin(BasePermission):
    """User must be an active company admin with an active company."""

    def has_permission(self, request, view):
        user = request.user
        if not (
            user
            and user.is_authenticated
            and getattr(user, "status", None) == "active"
            and getattr(user, "user_scope", None) == "company"
            and user.company_id is not None
            and getattr(user, "is_company_admin", False)
        ):
            return False
        # Block if company is suspended or disabled
        company_status = getattr(user.company, "status", None)
        if company_status in ("suspended", "disabled"):
            return False
        return True


class IsCompanyMember(BasePermission):
    """User must be an active member of an active company."""

    def has_permission(self, request, view):
        user = request.user
        if not (
            user
            and user.is_authenticated
            and getattr(user, "status", None) == "active"
            and getattr(user, "user_scope", None) == "company"
            and user.company_id is not None
        ):
            return False
        # Block if company is suspended or disabled
        company_status = getattr(user.company, "status", None)
        if company_status in ("suspended", "disabled"):
            return False
        return True


class HasPermission:
    """
    Factory: returns a permission class that checks for a specific
    permission code on the user's role.

    Usage:
        permission_classes = [HasPermission("company.users.invite")]
    """

    def __new__(cls, permission_code: str):
        class _HasPerm(BasePermission):
            def has_permission(self, request, view):
                user = request.user
                if not user or not user.is_authenticated:
                    return False
                if getattr(user, "status", None) != "active":
                    return False
                role = getattr(user, "role", None)
                if role is None:
                    return False
                return role.permissions.filter(code=permission_code).exists()

        _HasPerm.__name__ = f"HasPermission_{permission_code}"
        _HasPerm.__qualname__ = _HasPerm.__name__
        return _HasPerm
