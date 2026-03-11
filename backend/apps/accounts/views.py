"""
Authentication views for accounts app.
"""
import logging

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.exceptions import TokenError

from apps.accounts.serializers import (
    CustomTokenObtainPairSerializer,
    UserSerializer,
    ChangePasswordSerializer,
)
from apps.common.audit import log_auth_success, log_auth_failure, log_password_change


class LoginRateThrottle(AnonRateThrottle):
    """Strict throttle for login attempts — 5 requests/min per IP."""
    rate = "5/min"


class RefreshRateThrottle(AnonRateThrottle):
    """Strict throttle for token refresh — 10 requests/min per IP."""
    rate = "10/min"

User = get_user_model()
logger = logging.getLogger(__name__)


class LoginView(TokenObtainPairView):
    """
    POST /api/v1/auth/login/
    Returns access + refresh tokens with user profile.
    """

    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception as exc:
            # Log failed authentication attempt
            email = request.data.get("email", "")
            log_auth_failure(
                email=email,
                request=request,
                reason=str(exc.detail) if hasattr(exc, "detail") else str(exc),
            )
            raise
        # serializer.user is set by TokenObtainPairSerializer.validate()
        log_auth_success(user=serializer.user, request=request)
        return Response(serializer.validated_data)


class RefreshView(TokenRefreshView):
    """
    POST /api/v1/auth/refresh/
    Rotates refresh token and returns new access token.
    """

    permission_classes = [AllowAny]
    throttle_classes = [RefreshRateThrottle]


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    """
    GET /api/v1/auth/me/
    Returns current authenticated user profile.
    Also enforces real-time user/company status checks.
    """
    user = request.user

    # Check user status on every request (not just login)
    if user.status == User.Status.DISABLED:
        return Response(
            {"error": {"code": "account_disabled", "message": "Your account has been disabled."}},
            status=status.HTTP_403_FORBIDDEN,
        )

    # Check company status for company users
    if user.is_company_user and user.company:
        if user.company.status == "suspended":
            return Response(
                {"error": {"code": "company_suspended", "message": "Your company account has been suspended."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        if user.company.status == "disabled":
            return Response(
                {"error": {"code": "company_disabled", "message": "Your company account has been disabled."}},
                status=status.HTTP_403_FORBIDDEN,
            )

    serializer = UserSerializer(user)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password_view(request):
    """
    POST /api/v1/auth/change-password/
    Changes the authenticated user's password.
    """
    serializer = ChangePasswordSerializer(
        data=request.data,
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)

    request.user.set_password(serializer.validated_data["new_password"])
    request.user.save(update_fields=["password", "updated_at"])

    log_password_change(user=request.user, request=request)
    logger.info("Password changed for user %s", request.user.email)
    return Response(
        {"message": "Password updated successfully."},
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """
    POST /api/v1/auth/logout/
    Blacklists the provided refresh token.
    Body: {"refresh": "<token>"}
    """
    refresh_token = request.data.get("refresh")
    if not refresh_token:
        return Response(
            {"error": {"code": "bad_request", "message": "Refresh token is required."}},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
    except TokenError:
        # Token may already be blacklisted or invalid — still return 200
        pass

    logger.info("User %s logged out", request.user.email)
    return Response(
        {"message": "Successfully logged out."},
        status=status.HTTP_200_OK,
    )
