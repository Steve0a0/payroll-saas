"""
Tests for accounts app — User model, auth API, permissions.
"""
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.factories import (
    UserFactory,
    PlatformUserFactory,
    SuperUserFactory,
    CompanyFactory,
)
from apps.common.models import AuditLog

User = get_user_model()


# ===========================================================================
# User Model Tests
# ===========================================================================


class TestUserModel:
    """Tests for the custom User model."""

    def test_create_user(self):
        user = UserFactory()
        assert user.pk is not None
        assert user.email
        assert user.check_password("testpass123!")
        assert user.is_active
        assert not user.is_staff
        assert not user.is_superuser

    def test_create_superuser(self):
        user = SuperUserFactory()
        assert user.is_staff
        assert user.is_superuser
        assert user.user_scope == User.Scope.PLATFORM

    def test_email_is_unique(self):
        UserFactory(email="dup@test.com")
        with pytest.raises(Exception):
            UserFactory(email="dup@test.com")

    def test_full_name_property(self):
        user = UserFactory(first_name="John", last_name="Doe")
        assert user.full_name == "John Doe"

    def test_full_name_falls_back_to_email(self):
        user = UserFactory(first_name="", last_name="")
        assert user.full_name == user.email

    def test_is_platform_user(self):
        user = PlatformUserFactory()
        assert user.is_platform_user is True
        assert user.is_company_user is False

    def test_is_company_user(self):
        user = UserFactory()
        assert user.is_company_user is True
        assert user.is_platform_user is False

    def test_str_returns_email(self):
        user = UserFactory(email="str@test.com")
        assert str(user) == "str@test.com"


class TestUserManager:
    """Tests for the custom UserManager."""

    def test_create_user_normalizes_email(self):
        user = User.objects.create_user(email="Test@EXAMPLE.COM", password="pass123!")
        assert user.email == "Test@example.com"

    def test_create_user_requires_email(self):
        with pytest.raises(ValueError, match="email"):
            User.objects.create_user(email="", password="pass123!")

    def test_create_superuser_flags(self):
        user = User.objects.create_superuser(email="super@test.com", password="pass123!")
        assert user.is_staff is True
        assert user.is_superuser is True
        assert user.user_scope == "platform"


# ===========================================================================
# Auth API Tests
# ===========================================================================


class TestAuthLogin:
    """Tests for POST /api/v1/auth/login/"""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.client = APIClient()
        self.url = reverse("auth-login")
        self.user = UserFactory(email="login@test.com")

    def test_login_success(self):
        response = self.client.post(self.url, {"email": "login@test.com", "password": "testpass123!"}, format="json")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access" in data
        assert "refresh" in data
        assert data["user"]["email"] == "login@test.com"

    def test_login_wrong_password(self):
        response = self.client.post(self.url, {"email": "login@test.com", "password": "wrong"}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_nonexistent_user(self):
        response = self.client.post(self.url, {"email": "nobody@test.com", "password": "testpass123!"}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_creates_audit_log(self):
        self.client.post(self.url, {"email": "login@test.com", "password": "testpass123!"}, format="json")
        assert AuditLog.objects.filter(action="auth.login.success").exists()


class TestAuthRefresh:
    """Tests for POST /api/v1/auth/refresh/"""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.client = APIClient()
        self.user = UserFactory(email="refresh@test.com")
        login_resp = self.client.post(
            reverse("auth-login"),
            {"email": "refresh@test.com", "password": "testpass123!"},
            format="json",
        )
        self.refresh_token = login_resp.json()["refresh"]

    def test_refresh_success(self):
        url = reverse("auth-refresh")
        response = self.client.post(url, {"refresh": self.refresh_token}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.json()

    def test_refresh_invalid_token(self):
        url = reverse("auth-refresh")
        response = self.client.post(url, {"refresh": "invalid-token"}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestAuthMe:
    """Tests for GET /api/v1/auth/me/"""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.client = APIClient()
        self.user = UserFactory(email="me@test.com")
        login_resp = self.client.post(
            reverse("auth-login"),
            {"email": "me@test.com", "password": "testpass123!"},
            format="json",
        )
        self.access_token = login_resp.json()["access"]
        self.url = reverse("auth-me")

    def test_me_authenticated(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(self.url)
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["email"] == "me@test.com"

    def test_me_unauthenticated(self):
        response = self.client.get(self.url)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestChangePassword:
    """Tests for POST /api/v1/auth/change-password/"""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.client = APIClient()
        self.user = UserFactory(email="chpass@test.com")
        login_resp = self.client.post(
            reverse("auth-login"),
            {"email": "chpass@test.com", "password": "testpass123!"},
            format="json",
        )
        self.access_token = login_resp.json()["access"]
        self.url = reverse("auth-change-password")

    def test_change_password_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.post(self.url, {
            "old_password": "testpass123!",
            "new_password": "newpass456!",
        }, format="json")
        assert response.status_code == status.HTTP_200_OK
        # Verify new password works
        self.user.refresh_from_db()
        assert self.user.check_password("newpass456!")

    def test_change_password_wrong_old(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.post(self.url, {
            "old_password": "wrong",
            "new_password": "newpass456!",
        }, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_creates_audit(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        self.client.post(self.url, {
            "old_password": "testpass123!",
            "new_password": "newpass456!",
        }, format="json")
        assert AuditLog.objects.filter(action="auth.password.changed").exists()


class TestAuthLogout:
    """Tests for POST /api/v1/auth/logout/"""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.client = APIClient()
        self.user = UserFactory(email="logout@test.com")
        login_resp = self.client.post(
            reverse("auth-login"),
            {"email": "logout@test.com", "password": "testpass123!"},
            format="json",
        )
        tokens = login_resp.json()
        self.access_token = tokens["access"]
        self.refresh_token = tokens["refresh"]
        self.url = reverse("auth-logout")

    def test_logout_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.post(self.url, {"refresh": self.refresh_token}, format="json")
        assert response.status_code == status.HTTP_200_OK

    def test_logout_refresh_token_blacklisted(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        self.client.post(self.url, {"refresh": self.refresh_token}, format="json")
        # Trying to refresh with blacklisted token should fail
        response = self.client.post(reverse("auth-refresh"), {"refresh": self.refresh_token}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


# ===========================================================================
# Company & Tenant Isolation Tests
# ===========================================================================


class TestTenantIsolation:
    """Verify company-scoped data isolation."""

    def test_user_belongs_to_company(self):
        company = CompanyFactory()
        user = UserFactory(company=company)
        assert user.company == company
        assert user.company_id == company.pk

    def test_company_users_queryset(self):
        company1 = CompanyFactory()
        company2 = CompanyFactory()
        UserFactory(company=company1)
        UserFactory(company=company1)
        UserFactory(company=company2)
        assert User.objects.filter(company=company1).count() == 2
        assert User.objects.filter(company=company2).count() == 1
