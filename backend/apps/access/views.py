"""
Views for the access app.

Organized into:
  - Platform Admin views  (companies CRUD, suspend/reactivate, invite-admin)
  - Company Admin views   (users, invitations, settings, profile)
  - Public views          (validate / accept invitation)
  - Role list views
"""
import logging

from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from apps.access.models import Role, UserInvitation
from apps.access.permissions import IsActiveUser, IsCompanyAdmin, IsCompanyMember, IsPlatformAdmin
from apps.access.serializers import (
    AcceptInvitationSerializer,
    CompanyCreateSerializer,
    CompanySerializer,
    CompanySettingsSerializer,
    CompanyUpdateSerializer,
    InvitationSerializer,
    InviteUserSerializer,
    RoleListSerializer,
    RoleSerializer,
    UserDetailSerializer,
    UserListSerializer,
)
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
)
from apps.access.tasks import send_invitation_email
from apps.companies.models import Company, CompanySettings

logger = logging.getLogger(__name__)
User = get_user_model()


def _build_accept_url(raw_token: str) -> str:
    """Build the invitation accept URL from settings."""
    base = getattr(django_settings, "INVITATION_URL_BASE", "http://localhost:3000/invitations/accept")
    return f"{base}?token={raw_token}"


def _invitation_response(invitation, raw_token, http_status=status.HTTP_201_CREATED):
    """
    Return an invitation response.
    In DEBUG mode, include the accept_url so developers can see it.
    """
    data = InvitationSerializer(invitation).data
    if getattr(django_settings, "DEBUG", False):
        data["accept_url"] = _build_accept_url(raw_token)
    return Response(data, status=http_status)
User = get_user_model()


# ===================================================================
# Platform Admin — Company management
# ===================================================================

@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def platform_companies_view(request):
    """
    GET  /api/v1/platform-admin/companies/  — list all companies
    POST /api/v1/platform-admin/companies/  — create a new company
    """
    if request.method == "GET":
        qs = Company.objects.all().select_related("created_by")
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = request.query_params.get("search")
        if search:
            qs = qs.filter(name__icontains=search)

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(qs, request)
        serializer = CompanySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    # POST — create company
    serializer = CompanyCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    admin_email = data.pop("admin_email", None)

    company, _ = create_company(
        name=data["name"],
        actor=request.user,
        legal_name=data.get("legal_name", ""),
        display_name=data.get("display_name", ""),
        tax_id=data.get("tax_id", ""),
        country_code=data.get("country_code", "US"),
        timezone_str=data.get("timezone", "UTC"),
        currency=data.get("currency", "USD"),
        subdomain=data.get("subdomain", ""),
        primary_contact_email=data.get("primary_contact_email", ""),
        primary_contact_name=data.get("primary_contact_name", ""),
        notes=data.get("notes", ""),
        request=request,
    )

    # Optionally invite the first company admin
    invitation_data = None
    if admin_email:
        admin_role = Role.objects.get(code="company_admin")
        invitation, raw_token = create_invitation(
            email=admin_email,
            company=company,
            role=admin_role,
            invited_by=request.user,
            request=request,
        )
        send_invitation_email.delay(str(invitation.pk), raw_token)
        invitation_data = InvitationSerializer(invitation).data
        if getattr(django_settings, "DEBUG", False):
            invitation_data["accept_url"] = _build_accept_url(raw_token)

    response_data = CompanySerializer(company).data
    if invitation_data:
        response_data["initial_invitation"] = invitation_data

    return Response(response_data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH"])
@permission_classes([IsPlatformAdmin])
def platform_company_detail_view(request, company_id):
    """
    GET   /api/v1/platform-admin/companies/<id>/  — company details
    PATCH /api/v1/platform-admin/companies/<id>/  — update company
    """
    company = get_object_or_404(Company, pk=company_id)

    if request.method == "GET":
        return Response(CompanySerializer(company).data)

    # PATCH
    serializer = CompanyUpdateSerializer(
        data=request.data,
        context={"company": company},
    )
    serializer.is_valid(raise_exception=True)

    for field, value in serializer.validated_data.items():
        setattr(company, field, value)
    company.save()

    return Response(CompanySerializer(company).data)


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def platform_company_suspend_view(request, company_id):
    """POST /api/v1/platform-admin/companies/<id>/suspend/"""
    company = get_object_or_404(Company, pk=company_id)
    reason = request.data.get("reason", "")
    try:
        suspend_company(company=company, actor=request.user, reason=reason, request=request)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CompanySerializer(company).data)


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def platform_company_reactivate_view(request, company_id):
    """POST /api/v1/platform-admin/companies/<id>/reactivate/"""
    company = get_object_or_404(Company, pk=company_id)
    try:
        reactivate_company(company=company, actor=request.user, request=request)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CompanySerializer(company).data)


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def platform_company_disable_view(request, company_id):
    """POST /api/v1/platform-admin/companies/<id>/disable/"""
    company = get_object_or_404(Company, pk=company_id)
    reason = request.data.get("reason", "")
    try:
        disable_company(company=company, actor=request.user, reason=reason, request=request)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CompanySerializer(company).data)


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def platform_company_invite_admin_view(request, company_id):
    """
    POST /api/v1/platform-admin/companies/<id>/invite-admin/
    Platform admin invites the first company admin.
    Body: {"email": "admin@company.com"}
    """
    company = get_object_or_404(Company, pk=company_id)
    email = request.data.get("email")
    if not email:
        return Response(
            {"error": "Email is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    admin_role = get_object_or_404(Role, code="company_admin")
    try:
        invitation, raw_token = create_invitation(
            email=email,
            company=company,
            role=admin_role,
            invited_by=request.user,
            request=request,
        )
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    send_invitation_email.delay(str(invitation.pk), raw_token)
    return _invitation_response(invitation, raw_token)


# ===================================================================
# Company Admin — User management
# ===================================================================

@api_view(["GET"])
@permission_classes([IsCompanyMember])
def company_users_view(request):
    """
    GET /api/v1/company/users/
    List all users in the requesting user's company.
    """
    qs = User.objects.filter(
        company=request.user.company,
    ).select_related("role").order_by("-date_joined")

    status_filter = request.query_params.get("status")
    if status_filter:
        qs = qs.filter(status=status_filter)

    search = request.query_params.get("search")
    if search:
        from django.db.models import Q
        qs = qs.filter(Q(email__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search))

    from rest_framework.pagination import PageNumberPagination
    paginator = PageNumberPagination()
    paginator.page_size = 20
    page = paginator.paginate_queryset(qs, request)
    serializer = UserListSerializer(page, many=True)
    return paginator.get_paginated_response(serializer.data)


@api_view(["GET"])
@permission_classes([IsCompanyMember])
def company_user_detail_view(request, user_id):
    """
    GET /api/v1/company/users/<id>/
    """
    user = get_object_or_404(
        User,
        pk=user_id,
        company=request.user.company,
    )
    return Response(UserDetailSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsCompanyAdmin])
def company_invite_user_view(request):
    """
    POST /api/v1/company/users/invite/
    Company admin invites a new user to their company.
    Body: {"email": "...", "role_code": "hr"}
    """
    serializer = InviteUserSerializer(
        data=request.data,
        context={"role_scope": "company"},
    )
    serializer.is_valid(raise_exception=True)

    role = Role.objects.get(code=serializer.validated_data["role_code"], scope="company")

    try:
        invitation, raw_token = create_invitation(
            email=serializer.validated_data["email"],
            company=request.user.company,
            role=role,
            invited_by=request.user,
            request=request,
        )
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    send_invitation_email.delay(str(invitation.pk), raw_token)
    return _invitation_response(invitation, raw_token)


@api_view(["POST"])
@permission_classes([IsCompanyAdmin])
def company_user_change_role_view(request, user_id):
    """
    POST /api/v1/company/users/<id>/role/
    Body: {"role_code": "hr"}
    """
    user = get_object_or_404(User, pk=user_id, company=request.user.company)
    role_code = request.data.get("role_code")
    if not role_code:
        return Response({"error": "role_code is required."}, status=status.HTTP_400_BAD_REQUEST)

    role = get_object_or_404(Role, code=role_code, scope="company")
    assign_role(user=user, role=role, actor=request.user, request=request)
    return Response(UserDetailSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsCompanyAdmin])
def company_user_disable_view(request, user_id):
    """POST /api/v1/company/users/<id>/disable/"""
    user = get_object_or_404(User, pk=user_id, company=request.user.company)
    reason = request.data.get("reason", "")
    try:
        disable_user(user=user, actor=request.user, reason=reason, request=request)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(UserDetailSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsCompanyAdmin])
def company_user_reenable_view(request, user_id):
    """POST /api/v1/company/users/<id>/reenable/"""
    user = get_object_or_404(User, pk=user_id, company=request.user.company)
    try:
        reenable_user(user=user, actor=request.user, request=request)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(UserDetailSerializer(user).data)


# ===================================================================
# Company Admin — Invitations management
# ===================================================================

@api_view(["GET"])
@permission_classes([IsCompanyMember])
def company_invitations_view(request):
    """
    GET /api/v1/company/invitations/
    List all invitations for the requesting user's company.
    """
    qs = UserInvitation.objects.filter(
        company=request.user.company,
    ).select_related("role", "invited_by").order_by("-created_at")

    status_filter = request.query_params.get("status")
    if status_filter:
        qs = qs.filter(status=status_filter)

    from rest_framework.pagination import PageNumberPagination
    paginator = PageNumberPagination()
    paginator.page_size = 20
    page = paginator.paginate_queryset(qs, request)
    serializer = InvitationSerializer(page, many=True)
    return paginator.get_paginated_response(serializer.data)


@api_view(["POST"])
@permission_classes([IsCompanyAdmin])
def company_invitation_resend_view(request, invitation_id):
    """POST /api/v1/company/invitations/<id>/resend/"""
    invitation = get_object_or_404(
        UserInvitation,
        pk=invitation_id,
        company=request.user.company,
    )
    try:
        invitation, raw_token = resend_invitation(
            invitation=invitation, actor=request.user, request=request
        )
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    send_invitation_email.delay(str(invitation.pk), raw_token)
    return _invitation_response(invitation, raw_token, http_status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([IsCompanyAdmin])
def company_invitation_revoke_view(request, invitation_id):
    """POST /api/v1/company/invitations/<id>/revoke/"""
    invitation = get_object_or_404(
        UserInvitation,
        pk=invitation_id,
        company=request.user.company,
    )
    try:
        revoke_invitation(invitation=invitation, actor=request.user, request=request)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(InvitationSerializer(invitation).data)


# ===================================================================
# Company Admin — Settings
# ===================================================================

@api_view(["GET", "PATCH"])
@permission_classes([IsCompanyMember])
def company_settings_view(request):
    """
    GET/PATCH /api/v1/company/settings/
    View or update company settings.
    """
    company = request.user.company
    settings_obj, _ = CompanySettings.objects.get_or_create(company=company)

    if request.method == "GET":
        return Response(CompanySettingsSerializer(settings_obj).data)

    # PATCH — only admins can update
    if not getattr(request.user, "is_company_admin", False):
        return Response(
            {"error": "Only company admins can update settings."},
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = CompanySettingsSerializer(settings_obj, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["GET", "PATCH"])
@permission_classes([IsCompanyMember])
def company_profile_view(request):
    """
    GET/PATCH /api/v1/company/profile/
    View or update company profile (name, legal_name, etc).
    """
    company = request.user.company

    if request.method == "GET":
        return Response(CompanySerializer(company).data)

    # PATCH — only admins can update
    if not getattr(request.user, "is_company_admin", False):
        return Response(
            {"error": "Only company admins can update the company profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = CompanyUpdateSerializer(
        data=request.data,
        context={"company": company},
    )
    serializer.is_valid(raise_exception=True)

    for field, value in serializer.validated_data.items():
        setattr(company, field, value)
    company.save()

    return Response(CompanySerializer(company).data)


# ===================================================================
# Throttles
# ===================================================================

class InvitationRateThrottle(AnonRateThrottle):
    """Stricter throttle for invitation endpoints — 10 requests/min per IP."""
    rate = "10/min"


# ===================================================================
# Public — Invitation validate / accept
# ===================================================================

@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([InvitationRateThrottle])
def invitation_validate_view(request):
    """
    GET /api/v1/invitations/validate/?token=<raw_token>
    Validate an invitation token and return invitation details.
    """
    raw_token = request.query_params.get("token")
    if not raw_token:
        return Response({"error": "Token is required."}, status=status.HTTP_400_BAD_REQUEST)

    token_hash = UserInvitation.hash_token(raw_token)
    try:
        invitation = UserInvitation.objects.select_related(
            "company", "role"
        ).get(token_hash=token_hash)
    except UserInvitation.DoesNotExist:
        return Response({"error": "Invalid invitation token."}, status=status.HTTP_404_NOT_FOUND)

    if invitation.status != UserInvitation.Status.PENDING:
        return Response(
            {"error": f"This invitation has been {invitation.status}."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if invitation.is_expired:
        invitation.status = UserInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        return Response({"error": "This invitation has expired."}, status=status.HTTP_400_BAD_REQUEST)

    return Response({
        "email": invitation.email,
        "company_name": invitation.company.name,
        "role_name": invitation.role.name if invitation.role else None,
        "expires_at": invitation.expires_at,
    })


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([InvitationRateThrottle])
def invitation_accept_view(request):
    """
    POST /api/v1/invitations/accept/
    Accept an invitation and create the user account.
    Body: {"token": "...", "first_name": "...", "last_name": "...", "password": "..."}
    """
    serializer = AcceptInvitationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        user = accept_invitation(
            raw_token=serializer.validated_data["token"],
            first_name=serializer.validated_data["first_name"],
            last_name=serializer.validated_data["last_name"],
            password=serializer.validated_data["password"],
            request=request,
        )
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    # Generate tokens with custom claims (email, scope, company_id, role)
    from apps.accounts.serializers import CustomTokenObtainPairSerializer, UserSerializer
    refresh = CustomTokenObtainPairSerializer.get_token(user)

    return Response({
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }, status=status.HTTP_201_CREATED)


# ===================================================================
# Roles list
# ===================================================================

@api_view(["GET"])
@permission_classes([IsActiveUser])
def roles_list_view(request):
    """
    GET /api/v1/roles/
    List roles. Query param: ?scope=company|platform
    """
    qs = Role.objects.all()
    scope = request.query_params.get("scope")
    if scope:
        qs = qs.filter(scope=scope)

    # Non-platform users can only see company roles
    if not getattr(request.user, "is_platform_user", False):
        qs = qs.filter(scope="company")

    serializer = RoleListSerializer(qs, many=True)
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([IsActiveUser])
def role_detail_view(request, role_id):
    """
    GET /api/v1/roles/<id>/
    Get role details with permissions.
    """
    role = get_object_or_404(Role, pk=role_id)
    # Non-platform users can only see company roles
    if not getattr(request.user, "is_platform_user", False) and role.scope != "company":
        return Response(
            {"error": "Not found."},
            status=status.HTTP_404_NOT_FOUND,
        )
    serializer = RoleSerializer(role)
    return Response(serializer.data)
