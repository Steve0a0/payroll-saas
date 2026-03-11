"""
Custom permission classes for company-aware access control.
"""
from rest_framework.permissions import BasePermission


class IsAuthenticatedAndActive(BasePermission):
    """
    Allows access only to authenticated users with status='active'.
    """

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "status", None) == "active"
        )


class IsPlatformUser(BasePermission):
    """
    Allows access only to platform-scoped users.
    """

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "is_platform_user", False)
        )


class IsCompanyUser(BasePermission):
    """
    Allows access only to company-scoped users with an assigned company.
    """

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "is_company_user", False)
            and request.user.company_id is not None
        )


class IsSuperAdmin(BasePermission):
    """
    Allows access only to superusers.
    """

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser
        )


class BelongsToSameCompany(BasePermission):
    """
    Object-level permission that checks if the requesting user
    belongs to the same company as the target object.
    The object must have a `company` or `company_id` attribute.
    """

    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False

        # Platform users can access any company object
        if getattr(request.user, "is_platform_user", False):
            return True

        obj_company_id = getattr(obj, "company_id", None)
        return obj_company_id is not None and obj_company_id == request.user.company_id
