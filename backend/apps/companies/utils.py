"""
Tenant utilities — company resolution and scoping helpers.
"""
from django.http import Http404


def get_request_company(request):
    """
    Resolve the company from the authenticated user.
    Platform users may optionally specify a company via
    X-Company-ID header for impersonation.
    Returns the Company instance or None.
    """
    user = request.user

    if not user.is_authenticated:
        return None

    if user.is_platform_user:
        # Platform users can scope to any company via header
        header_company_id = request.headers.get("X-Company-ID")
        if header_company_id:
            from apps.companies.models import Company

            try:
                return Company.objects.get(id=header_company_id, status=Company.Status.ACTIVE)
            except Company.DoesNotExist:
                raise Http404("Company not found.")
        return user.company  # may be None for platform users

    return user.company
