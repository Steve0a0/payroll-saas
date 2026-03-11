"""
Tenant-aware view mixins for company-scoped querysets.
"""
from apps.companies.utils import get_request_company


class CompanyScopedMixin:
    """
    Mixin for DRF views that automatically scopes querysets
    to the current user's company.

    Requirements:
    - The model must have a `company` foreign key.
    - Must be used with views that have `self.request`.
    """

    def get_queryset(self):
        qs = super().get_queryset()
        company = get_request_company(self.request)
        if company:
            return qs.filter(company=company)
        # Platform users without header get all (for admin views)
        if self.request.user.is_platform_user:
            return qs
        return qs.none()

    def perform_create(self, serializer):
        """Auto-inject company on creation."""
        company = get_request_company(self.request)
        serializer.save(company=company)
