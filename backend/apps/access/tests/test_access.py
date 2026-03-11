"""
Tests for the access app — models, services, and API endpoints.
"""
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

from apps.access.models import Permission, Role, RolePermission, UserInvitation
from apps.access.services import (
    accept_invitation,
    assign_role,
    create_company,
    create_invitation,
    disable_company,
    disable_user,
    reactivate_company,
    reenable_user,
    resend_invitation,
    revoke_invitation,
    suspend_company,
    expire_stale_invitations_bulk,
)
from apps.companies.models import Company, CompanySettings

User = get_user_model()


# ===================================================================
# Fixtures
# ===================================================================

@pytest.fixture
def platform_super_admin_role(db):
    return Role.objects.create(
        code="platform_super_admin",
        name="Platform Super Admin",
        scope="platform",
        is_system_role=True,
    )


@pytest.fixture
def company_admin_role(db):
    return Role.objects.create(
        code="company_admin",
        name="Company Admin",
        scope="company",
        is_system_role=True,
    )


@pytest.fixture
def hr_role(db):
    return Role.objects.create(
        code="hr",
        name="HR",
        scope="company",
        is_system_role=True,
    )


@pytest.fixture
def viewer_role(db):
    return Role.objects.create(
        code="viewer",
        name="Viewer",
        scope="company",
        is_system_role=True,
    )


@pytest.fixture
def platform_admin(db, platform_super_admin_role):
    user = User.objects.create_user(
        email="platform@admin.com",
        password="Test1234!",
        user_scope="platform",
        status="active",
        role=platform_super_admin_role,
        is_staff=True,
    )
    return user


@pytest.fixture
def company(db, platform_admin):
    company = Company.objects.create(
        name="Test Corp",
        subdomain="testcorp",
        status=Company.Status.ACTIVE,
        activated_at=timezone.now(),
        created_by=platform_admin,
    )
    CompanySettings.objects.create(company=company)
    return company


@pytest.fixture
def draft_company(db, platform_admin):
    company = Company.objects.create(
        name="Draft Corp",
        subdomain="draftcorp",
        status=Company.Status.DRAFT,
        created_by=platform_admin,
    )
    CompanySettings.objects.create(company=company)
    return company


@pytest.fixture
def company_admin_user(db, company, company_admin_role):
    return User.objects.create_user(
        email="admin@testcorp.com",
        password="Test1234!",
        company=company,
        user_scope="company",
        status="active",
        role=company_admin_role,
    )


@pytest.fixture
def company_viewer_user(db, company, viewer_role):
    return User.objects.create_user(
        email="viewer@testcorp.com",
        password="Test1234!",
        company=company,
        user_scope="company",
        status="active",
        role=viewer_role,
    )


# ===================================================================
# Model tests
# ===================================================================

class TestRoleModel:
    def test_create_role(self, db):
        role = Role.objects.create(code="test_role", name="Test Role", scope="company")
        assert str(role) == "company:test_role"
        assert role.is_system_role is False

    def test_role_permission_through(self, db):
        role = Role.objects.create(code="test", name="Test", scope="company")
        perm = Permission.objects.create(code="test.perm", name="Test Perm", scope="company")
        RolePermission.objects.create(role=role, permission=perm)
        assert perm in role.permissions.all()


class TestInvitationModel:
    def test_generate_token(self):
        raw, hashed = UserInvitation.generate_token()
        assert len(raw) > 20
        assert len(hashed) == 64
        assert UserInvitation.hash_token(raw) == hashed

    def test_is_expired(self, db, company, company_admin_role):
        _, token_hash = UserInvitation.generate_token()
        inv = UserInvitation.objects.create(
            email="test@example.com",
            company=company,
            role=company_admin_role,
            token_hash=token_hash,
            expires_at=timezone.now() - timedelta(hours=1),
        )
        assert inv.is_expired is True
        assert inv.is_valid is False

    def test_is_valid(self, db, company, company_admin_role):
        _, token_hash = UserInvitation.generate_token()
        inv = UserInvitation.objects.create(
            email="test@example.com",
            company=company,
            role=company_admin_role,
            token_hash=token_hash,
            expires_at=timezone.now() + timedelta(hours=24),
        )
        assert inv.is_valid is True
        assert inv.is_expired is False


# ===================================================================
# Service tests — Company lifecycle
# ===================================================================

class TestCompanyServices:
    def test_create_company(self, platform_admin):
        company, settings = create_company(
            name="New Corp",
            actor=platform_admin,
            subdomain="newcorp",
        )
        assert company.status == Company.Status.DRAFT
        assert company.created_by == platform_admin
        assert settings is not None

    def test_activate_company(self, draft_company, platform_admin):
        from apps.access.services import activate_company
        result = activate_company(company=draft_company, actor=platform_admin)
        assert result.status == Company.Status.ACTIVE
        assert result.activated_at is not None

    def test_suspend_company(self, company, platform_admin):
        result = suspend_company(company=company, actor=platform_admin, reason="Test")
        assert result.status == Company.Status.SUSPENDED
        assert result.suspended_at is not None

    def test_reactivate_company(self, company, platform_admin):
        company.status = Company.Status.SUSPENDED
        company.suspended_at = timezone.now()
        company.save()
        result = reactivate_company(company=company, actor=platform_admin)
        assert result.status == Company.Status.ACTIVE

    def test_disable_company(self, company, platform_admin):
        result = disable_company(company=company, actor=platform_admin)
        assert result.status == Company.Status.DISABLED
        assert result.disabled_at is not None

    def test_cannot_suspend_draft(self, draft_company, platform_admin):
        with pytest.raises(ValueError, match="Cannot suspend"):
            suspend_company(company=draft_company, actor=platform_admin)

    def test_cannot_reactivate_active(self, company, platform_admin):
        with pytest.raises(ValueError, match="Cannot reactivate"):
            reactivate_company(company=company, actor=platform_admin)


# ===================================================================
# Service tests — Invitation lifecycle
# ===================================================================

class TestInvitationServices:
    def test_create_invitation(self, company, company_admin_user, company_admin_role):
        invitation, raw_token = create_invitation(
            email="new@user.com",
            company=company,
            role=company_admin_role,
            invited_by=company_admin_user,
        )
        assert invitation.status == UserInvitation.Status.PENDING
        assert len(raw_token) > 20
        assert invitation.token_hash == UserInvitation.hash_token(raw_token)

    def test_accept_invitation(self, company, company_admin_user, hr_role):
        invitation, raw_token = create_invitation(
            email="join@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        user = accept_invitation(
            raw_token=raw_token,
            first_name="John",
            last_name="Doe",
            password="Secure1234!",
        )
        assert user.email == "join@test.com"
        assert user.first_name == "John"
        assert user.company == company
        assert user.role == hr_role
        assert user.status == User.Status.ACTIVE

        invitation.refresh_from_db()
        assert invitation.status == UserInvitation.Status.ACCEPTED
        assert invitation.accepted_user == user

    def test_accept_invitation_activates_draft_company(
        self, draft_company, platform_admin, company_admin_role
    ):
        invitation, raw_token = create_invitation(
            email="first@admin.com",
            company=draft_company,
            role=company_admin_role,
            invited_by=platform_admin,
        )
        user = accept_invitation(
            raw_token=raw_token,
            first_name="First",
            last_name="Admin",
            password="Secure1234!",
        )
        draft_company.refresh_from_db()
        assert draft_company.status == Company.Status.ACTIVE

    def test_accept_invalid_token(self):
        with pytest.raises(ValueError, match="Invalid invitation token"):
            accept_invitation(
                raw_token="bogus-token",
                first_name="X",
                last_name="Y",
                password="Test1234!",
            )

    def test_accept_expired_invitation(self, company, company_admin_user, hr_role):
        invitation, raw_token = create_invitation(
            email="expired@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        # Force expire
        invitation.expires_at = timezone.now() - timedelta(hours=1)
        invitation.save()

        with pytest.raises(ValueError, match="expired"):
            accept_invitation(
                raw_token=raw_token,
                first_name="X",
                last_name="Y",
                password="Test1234!",
            )

    def test_accept_invitation_duplicate_email(self, company, company_admin_user, hr_role):
        """Accepting an invitation when a user with that email already exists
        should raise a friendly ValueError instead of an IntegrityError 500."""
        email = "dupe@test.com"
        # Create the user first
        User.objects.create_user(email=email, password="Existing1!", first_name="A", last_name="B")
        # Create an invitation for the same email
        invitation, raw_token = create_invitation(
            email=email,
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        with pytest.raises(ValueError, match="already exists"):
            accept_invitation(
                raw_token=raw_token,
                first_name="X",
                last_name="Y",
                password="Test1234!",
            )

    def test_resend_invitation(self, company, company_admin_user, hr_role):
        invitation, old_token = create_invitation(
            email="resend@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        old_hash = invitation.token_hash
        updated, new_token = resend_invitation(
            invitation=invitation,
            actor=company_admin_user,
        )
        assert updated.token_hash != old_hash
        assert new_token != old_token

    def test_revoke_invitation(self, company, company_admin_user, hr_role):
        invitation, _ = create_invitation(
            email="revoke@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        revoked = revoke_invitation(invitation=invitation, actor=company_admin_user)
        assert revoked.status == UserInvitation.Status.REVOKED

    def test_duplicate_invitation_cancels_previous(
        self, company, company_admin_user, hr_role
    ):
        first_inv, _ = create_invitation(
            email="dup@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        second_inv, _ = create_invitation(
            email="dup@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        first_inv.refresh_from_db()
        assert first_inv.status == UserInvitation.Status.CANCELLED
        assert second_inv.status == UserInvitation.Status.PENDING

    def test_expire_stale_invitations_bulk(self, company, company_admin_user, hr_role):
        invitation, _ = create_invitation(
            email="stale@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        invitation.expires_at = timezone.now() - timedelta(hours=1)
        invitation.save()

        count = expire_stale_invitations_bulk()
        assert count == 1

        invitation.refresh_from_db()
        assert invitation.status == UserInvitation.Status.EXPIRED


# ===================================================================
# Service tests — User lifecycle & roles
# ===================================================================

class TestUserServices:
    def test_assign_role(self, company_admin_user, company_viewer_user, hr_role):
        assign_role(user=company_viewer_user, role=hr_role, actor=company_admin_user)
        company_viewer_user.refresh_from_db()
        assert company_viewer_user.role == hr_role

    def test_disable_user(self, company_admin_user, company_viewer_user):
        result = disable_user(user=company_viewer_user, actor=company_admin_user)
        assert result.status == User.Status.DISABLED
        assert result.is_active is False
        assert result.disabled_by == company_admin_user

    def test_reenable_user(self, company_admin_user, company_viewer_user):
        disable_user(user=company_viewer_user, actor=company_admin_user)
        result = reenable_user(user=company_viewer_user, actor=company_admin_user)
        assert result.status == User.Status.ACTIVE
        assert result.is_active is True
        assert result.disabled_by is None

    def test_last_admin_protection(self, company_admin_user, platform_admin):
        with pytest.raises(ValueError, match="last active Company Admin"):
            disable_user(user=company_admin_user, actor=platform_admin)

    def test_last_admin_protection_allows_with_second_admin(
        self, company, company_admin_user, company_admin_role, platform_admin
    ):
        """When there's a second admin, the first can be disabled."""
        User.objects.create_user(
            email="admin2@testcorp.com",
            password="Test1234!",
            company=company,
            user_scope="company",
            status="active",
            role=company_admin_role,
        )
        # Should not raise
        disable_user(user=company_admin_user, actor=platform_admin)
        company_admin_user.refresh_from_db()
        assert company_admin_user.status == User.Status.DISABLED


# ===================================================================
# API endpoint tests
# ===================================================================

@pytest.fixture
def platform_client(platform_admin):
    """Returns a DRF APIClient authenticated as the platform admin."""
    from rest_framework.test import APIClient
    from rest_framework_simplejwt.tokens import RefreshToken

    client = APIClient()
    refresh = RefreshToken.for_user(platform_admin)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


@pytest.fixture
def company_admin_client(company_admin_user):
    """Returns a DRF APIClient authenticated as the company admin."""
    from rest_framework.test import APIClient
    from rest_framework_simplejwt.tokens import RefreshToken

    client = APIClient()
    refresh = RefreshToken.for_user(company_admin_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


@pytest.fixture
def viewer_client(company_viewer_user):
    """Returns a DRF APIClient authenticated as a company viewer."""
    from rest_framework.test import APIClient
    from rest_framework_simplejwt.tokens import RefreshToken

    client = APIClient()
    refresh = RefreshToken.for_user(company_viewer_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


class TestPlatformAdminAPI:
    def test_list_companies(self, platform_client, company):
        resp = platform_client.get("/api/v1/platform-admin/companies/")
        assert resp.status_code == 200
        assert resp.data["count"] >= 1

    def test_create_company(self, platform_client):
        resp = platform_client.post(
            "/api/v1/platform-admin/companies/",
            {"name": "API Corp", "subdomain": "apicorp"},
            format="json",
        )
        assert resp.status_code == 201
        assert resp.data["name"] == "API Corp"
        assert resp.data["status"] == "draft"

    def test_get_company_detail(self, platform_client, company):
        resp = platform_client.get(f"/api/v1/platform-admin/companies/{company.id}/")
        assert resp.status_code == 200
        assert resp.data["name"] == company.name

    def test_suspend_company(self, platform_client, company):
        resp = platform_client.post(
            f"/api/v1/platform-admin/companies/{company.id}/suspend/"
        )
        assert resp.status_code == 200
        assert resp.data["status"] == "suspended"

    def test_company_crud_forbidden_for_viewer(self, viewer_client):
        resp = viewer_client.get("/api/v1/platform-admin/companies/")
        assert resp.status_code == 403

    def test_invite_admin(self, platform_client, company, company_admin_role):
        resp = platform_client.post(
            f"/api/v1/platform-admin/companies/{company.id}/invite-admin/",
            {"email": "newadmin@company.com"},
            format="json",
        )
        assert resp.status_code == 201
        assert resp.data["email"] == "newadmin@company.com"


class TestCompanyUsersAPI:
    def test_list_users(self, company_admin_client, company_admin_user):
        resp = company_admin_client.get("/api/v1/company/users/")
        assert resp.status_code == 200
        assert resp.data["count"] >= 1

    def test_invite_user(self, company_admin_client, hr_role):
        resp = company_admin_client.post(
            "/api/v1/company/users/invite/",
            {"email": "newhr@company.com", "role_code": "hr"},
            format="json",
        )
        assert resp.status_code == 201
        assert resp.data["email"] == "newhr@company.com"

    def test_viewer_cannot_invite(self, viewer_client, hr_role):
        resp = viewer_client.post(
            "/api/v1/company/users/invite/",
            {"email": "hack@company.com", "role_code": "hr"},
            format="json",
        )
        assert resp.status_code == 403

    def test_change_role(self, company_admin_client, company_viewer_user, hr_role):
        resp = company_admin_client.post(
            f"/api/v1/company/users/{company_viewer_user.id}/role/",
            {"role_code": "hr"},
            format="json",
        )
        assert resp.status_code == 200

    def test_disable_user(self, company_admin_client, company_viewer_user):
        resp = company_admin_client.post(
            f"/api/v1/company/users/{company_viewer_user.id}/disable/"
        )
        assert resp.status_code == 200
        assert resp.data["status"] == "disabled"

    def test_reenable_user(self, company_admin_client, company_viewer_user):
        company_admin_client.post(
            f"/api/v1/company/users/{company_viewer_user.id}/disable/"
        )
        resp = company_admin_client.post(
            f"/api/v1/company/users/{company_viewer_user.id}/reenable/"
        )
        assert resp.status_code == 200
        assert resp.data["status"] == "active"


class TestCompanyInvitationsAPI:
    def test_list_invitations(self, company_admin_client, company, company_admin_user, hr_role):
        create_invitation(
            email="inv@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        resp = company_admin_client.get("/api/v1/company/invitations/")
        assert resp.status_code == 200
        assert resp.data["count"] >= 1


class TestInvitationPublicAPI:
    def test_validate_invitation(self, company, company_admin_user, hr_role):
        from rest_framework.test import APIClient
        client = APIClient()

        invitation, raw_token = create_invitation(
            email="validate@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        resp = client.get(f"/api/v1/invitations/validate/?token={raw_token}")
        assert resp.status_code == 200
        assert resp.data["email"] == "validate@test.com"

    def test_validate_invalid_token(self):
        from rest_framework.test import APIClient
        client = APIClient()
        resp = client.get("/api/v1/invitations/validate/?token=bogus")
        assert resp.status_code == 404

    def test_accept_invitation(self, company, company_admin_user, hr_role):
        from rest_framework.test import APIClient
        client = APIClient()

        _, raw_token = create_invitation(
            email="accept@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        resp = client.post(
            "/api/v1/invitations/accept/",
            {
                "token": raw_token,
                "first_name": "Jane",
                "last_name": "Smith",
                "password": "Secure1234!",
            },
            format="json",
        )
        assert resp.status_code == 201
        assert "access" in resp.data
        assert "refresh" in resp.data
        assert resp.data["user"]["email"] == "accept@test.com"


class TestRolesAPI:
    def test_list_roles(self, company_admin_client, company_admin_role):
        resp = company_admin_client.get("/api/v1/roles/")
        assert resp.status_code == 200
        assert len(resp.data) >= 1

    def test_company_user_only_sees_company_roles(
        self, company_admin_client, company_admin_role, platform_super_admin_role
    ):
        resp = company_admin_client.get("/api/v1/roles/")
        assert resp.status_code == 200
        scopes = {r["scope"] for r in resp.data}
        assert "platform" not in scopes


class TestCompanySettingsAPI:
    def test_get_settings(self, company_admin_client, company):
        resp = company_admin_client.get("/api/v1/company/settings/")
        assert resp.status_code == 200
        assert "payroll_frequency" in resp.data

    def test_update_settings(self, company_admin_client, company):
        resp = company_admin_client.patch(
            "/api/v1/company/settings/",
            {"pay_day": 15},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.data["pay_day"] == 15

    def test_viewer_cannot_update_settings(self, viewer_client, company):
        resp = viewer_client.patch(
            "/api/v1/company/settings/",
            {"pay_day": 15},
            format="json",
        )
        assert resp.status_code == 403


class TestCompanyProfileAPI:
    def test_get_profile(self, company_admin_client, company):
        resp = company_admin_client.get("/api/v1/company/profile/")
        assert resp.status_code == 200
        assert resp.data["name"] == company.name

    def test_update_profile(self, company_admin_client, company):
        resp = company_admin_client.patch(
            "/api/v1/company/profile/",
            {"name": "Updated Corp"},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.data["name"] == "Updated Corp"

    def test_viewer_cannot_update_profile(self, viewer_client, company):
        resp = viewer_client.patch(
            "/api/v1/company/profile/",
            {"name": "Hacked Corp"},
            format="json",
        )
        assert resp.status_code == 403


# ===================================================================
# Tenant isolation test
# ===================================================================

class TestTenantIsolation:
    def test_company_users_isolated(
        self, company_admin_client, company, company_admin_role, viewer_role
    ):
        """Company admin should only see users from their own company."""
        other = Company.objects.create(
            name="Other Corp",
            subdomain="othercorp",
            status="active",
        )
        User.objects.create_user(
            email="other@othercorp.com",
            password="Test1234!",
            company=other,
            user_scope="company",
            status="active",
            role=viewer_role,
        )

        resp = company_admin_client.get("/api/v1/company/users/")
        emails = [u["email"] for u in resp.data["results"]]
        assert "other@othercorp.com" not in emails


# ===================================================================
# Gap-fill tests — security & edge cases
# ===================================================================

class TestInvitationReplay:
    """Accepting an already-accepted invitation must fail."""

    def test_accept_replay_rejected(self, company, company_admin_user, hr_role):
        from rest_framework.test import APIClient

        _, raw_token = create_invitation(
            email="replay@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        client = APIClient()

        # First accept — should succeed
        resp = client.post(
            "/api/v1/invitations/accept/",
            {"token": raw_token, "first_name": "A", "last_name": "B", "password": "Secure1234!"},
            format="json",
        )
        assert resp.status_code == 201

        # Second accept — should fail
        resp = client.post(
            "/api/v1/invitations/accept/",
            {"token": raw_token, "first_name": "A", "last_name": "B", "password": "Secure1234!"},
            format="json",
        )
        assert resp.status_code == 400


class TestRevokedInviteReject:
    """Accepting a revoked invitation must fail."""

    def test_accept_revoked_invitation(self, company, company_admin_user, hr_role):
        from rest_framework.test import APIClient

        invitation, raw_token = create_invitation(
            email="revoked@test.com",
            company=company,
            role=hr_role,
            invited_by=company_admin_user,
        )
        revoke_invitation(invitation=invitation, actor=company_admin_user)

        client = APIClient()
        resp = client.post(
            "/api/v1/invitations/accept/",
            {"token": raw_token, "first_name": "A", "last_name": "B", "password": "Secure1234!"},
            format="json",
        )
        assert resp.status_code == 400


class TestDisabledUserBlocked:
    """A disabled user must be blocked at login and on authenticated endpoints."""

    def test_disabled_user_cannot_login(self, company_admin_user, company_viewer_user):
        from rest_framework.test import APIClient

        disable_user(user=company_viewer_user, actor=company_admin_user)

        client = APIClient()
        resp = client.post(
            "/api/v1/auth/login/",
            {"email": "viewer@testcorp.com", "password": "Test1234!"},
            format="json",
        )
        # Login view should reject disabled (is_active=False) users
        assert resp.status_code == 401

    def test_disabled_user_me_returns_401(self, company_admin_user, company_viewer_user):
        from rest_framework.test import APIClient
        from rest_framework_simplejwt.tokens import RefreshToken

        # Get token BEFORE disabling
        refresh = RefreshToken.for_user(company_viewer_user)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")

        # Now disable the user
        disable_user(user=company_viewer_user, actor=company_admin_user)

        # SimpleJWT checks is_active on every request; disabled user gets 401
        resp = client.get("/api/v1/auth/me/")
        assert resp.status_code == 401


class TestLastAdminDemotionGuard:
    """Demoting the sole company admin to a non-admin role must fail."""

    def test_demote_last_admin_rejected(self, company_admin_user, platform_admin, viewer_role):
        with pytest.raises(ValueError, match="Cannot demote the last active Company Admin"):
            assign_role(user=company_admin_user, role=viewer_role, actor=platform_admin)

    def test_demote_admin_allowed_with_second_admin(
        self, company, company_admin_user, company_admin_role, platform_admin, viewer_role
    ):
        """When there's a second admin, the first can be demoted."""
        User.objects.create_user(
            email="admin2@testcorp.com",
            password="Test1234!",
            company=company,
            user_scope="company",
            status="active",
            role=company_admin_role,
        )
        assign_role(user=company_admin_user, role=viewer_role, actor=platform_admin)
        company_admin_user.refresh_from_db()
        assert company_admin_user.role == viewer_role


class TestSuspendedCompanyBlocked:
    """Users of a suspended company must be blocked on all company endpoints."""

    def test_suspended_company_users_blocked_on_api(
        self, company_admin_client, company, platform_admin
    ):
        suspend_company(company=company, actor=platform_admin)

        resp = company_admin_client.get("/api/v1/company/users/")
        assert resp.status_code == 403

    def test_suspended_company_admin_blocked_on_invite(
        self, company_admin_client, company, platform_admin, hr_role
    ):
        suspend_company(company=company, actor=platform_admin)

        resp = company_admin_client.post(
            "/api/v1/company/users/invite/",
            {"email": "new@test.com", "role_code": "hr"},
            format="json",
        )
        assert resp.status_code == 403


class TestPlatformRecoverAdminlessCompany:
    """Platform admin can invite an admin to a company with no active admins."""

    def test_invite_admin_to_adminless_company(
        self, platform_client, company, company_admin_user, company_admin_role, platform_admin
    ):
        # Directly set all admins to disabled in the DB to bypass the
        # service-layer last-admin guard (we need zero active admins).
        User.objects.filter(
            company=company, role__code="company_admin"
        ).update(status="disabled", is_active=False)

        # Company now has zero active admins
        active_admins = User.objects.filter(
            company=company, role__code="company_admin", status="active"
        ).count()
        assert active_admins == 0

        # Platform admin can still invite a new admin
        resp = platform_client.post(
            f"/api/v1/platform-admin/companies/{company.id}/invite-admin/",
            {"email": "recovery@test.com"},
            format="json",
        )
        assert resp.status_code == 201
        assert resp.data["email"] == "recovery@test.com"
