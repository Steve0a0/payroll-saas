"""
Root URL configuration for Payroll SaaS.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from apps.access.urls import (
    platform_admin_urlpatterns,
    company_urlpatterns,
    invitation_urlpatterns,
    role_urlpatterns,
)
from apps.compensation.urls import employee_assignment_urlpatterns

urlpatterns = [
    # ---------- Admin ----------
    path("admin/", admin.site.urls),
]

# Debug toolbar (only in local with toolbar enabled)
if settings.DEBUG and "debug_toolbar" in settings.INSTALLED_APPS:
    import debug_toolbar
    urlpatterns += [
        path("__debug__/", include(debug_toolbar.urls)),
    ]

urlpatterns += [

    # ---------- Health checks ----------
    path("health/", include("apps.common.urls")),

    # ---------- API Schema & Docs ----------
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),

    # ---------- API v1 ----------
    path("api/v1/", include("apps.common.api_urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/platform-admin/", include(platform_admin_urlpatterns)),
    path("api/v1/company/", include(company_urlpatterns)),
    path("api/v1/invitations/", include(invitation_urlpatterns)),
    path("api/v1/roles/", include(role_urlpatterns)),

    # ---------- Employees & Compensation ----------
    path("api/v1/employees/", include("apps.employees.urls")),
    path("api/v1/compensation/", include("apps.compensation.urls")),
    path("api/v1/employees/employees/", include(employee_assignment_urlpatterns)),

    # ---------- Payroll ----------
    path("api/v1/payroll/", include("apps.payroll.urls")),

    # ---------- Claims & Reimbursements ----------
    path("api/v1/", include("apps.claims.urls")),
]
