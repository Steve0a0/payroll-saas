"""
Authentication URL routes — mounted at /api/v1/auth/.
"""
from django.urls import path

from apps.accounts.views import (
    LoginView,
    RefreshView,
    me_view,
    change_password_view,
    logout_view,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("me/", me_view, name="auth-me"),
    path("change-password/", change_password_view, name="auth-change-password"),
    path("logout/", logout_view, name="auth-logout"),
]
