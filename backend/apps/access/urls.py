"""
URL patterns for the access app.

Mounted at:
  /api/v1/platform-admin/  — platform admin views
  /api/v1/company/          — company-scoped views
  /api/v1/invitations/      — public invitation views
  /api/v1/roles/            — role listing
"""
from django.urls import path

from apps.access import views

# Platform admin routes
platform_admin_urlpatterns = [
    path("companies/", views.platform_companies_view, name="platform-companies-list"),
    path("companies/<uuid:company_id>/", views.platform_company_detail_view, name="platform-company-detail"),
    path("companies/<uuid:company_id>/suspend/", views.platform_company_suspend_view, name="platform-company-suspend"),
    path(
        "companies/<uuid:company_id>/reactivate/",
        views.platform_company_reactivate_view,
        name="platform-company-reactivate",
    ),
    path(
        "companies/<uuid:company_id>/disable/",
        views.platform_company_disable_view,
        name="platform-company-disable",
    ),
    path(
        "companies/<uuid:company_id>/invite-admin/",
        views.platform_company_invite_admin_view,
        name="platform-company-invite-admin",
    ),
]

# Company-scoped routes
company_urlpatterns = [
    path("users/", views.company_users_view, name="company-users-list"),
    path("users/invite/", views.company_invite_user_view, name="company-invite-user"),
    path("users/<uuid:user_id>/", views.company_user_detail_view, name="company-user-detail"),
    path("users/<uuid:user_id>/role/", views.company_user_change_role_view, name="company-user-change-role"),
    path("users/<uuid:user_id>/disable/", views.company_user_disable_view, name="company-user-disable"),
    path("users/<uuid:user_id>/reenable/", views.company_user_reenable_view, name="company-user-reenable"),
    path("invitations/", views.company_invitations_view, name="company-invitations-list"),
    path(
        "invitations/<uuid:invitation_id>/resend/",
        views.company_invitation_resend_view,
        name="company-invitation-resend",
    ),
    path(
        "invitations/<uuid:invitation_id>/revoke/",
        views.company_invitation_revoke_view,
        name="company-invitation-revoke",
    ),
    path("settings/", views.company_settings_view, name="company-settings"),
    path("profile/", views.company_profile_view, name="company-profile"),
]

# Public invitation routes
invitation_urlpatterns = [
    path("validate/", views.invitation_validate_view, name="invitation-validate"),
    path("accept/", views.invitation_accept_view, name="invitation-accept"),
]

# Role routes
role_urlpatterns = [
    path("", views.roles_list_view, name="roles-list"),
    path("<uuid:role_id>/", views.role_detail_view, name="role-detail"),
]
