"""
Custom permissions for the Claims & Reimbursements app.
"""
from rest_framework.permissions import BasePermission


class IsClaimOwner(BasePermission):
    """
    Allow access only if the authenticated user is the employee who owns
    the claim (matched via ``request.user`` → Employee link) *or* via
    company-scoped employee lookup.
    """

    def has_object_permission(self, request, view, obj):
        # obj is a Claim
        user = request.user
        if not user or not user.is_authenticated:
            return False
        # The claim's employee.user field may link to the request user
        employee = getattr(obj, "employee", None)
        if employee and hasattr(employee, "user_id"):
            return employee.user_id == user.pk
        # Fallback: company must match and we rely on queryset filtering
        return False


class IsClaimApprover(BasePermission):
    """
    Allow approval/reject actions for users who are Company Admin, HR,
    Finance, or Payroll Admin.

    In MVP, any company member with an admin-level role may approve.
    """
    APPROVER_ROLES = {
        "company_admin", "hr", "payroll_admin", "finance",
    }

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        role = getattr(user, "role", None)
        if role and role.code in self.APPROVER_ROLES:
            return True
        # Company admins via is_company_admin property
        if getattr(user, "is_company_admin", False):
            return True
        return False
