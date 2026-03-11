"""
Access & permissions models — Role, Permission, RolePermission, UserInvitation.
"""
import hashlib
import secrets
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import TimestampedModel


class Permission(TimestampedModel):
    """
    A granular permission that can be assigned to roles.
    """

    class Scope(models.TextChoices):
        PLATFORM = "platform", "Platform"
        COMPANY = "company", "Company"

    code = models.CharField(max_length=100, unique=True, db_index=True)
    name = models.CharField(max_length=200)
    scope = models.CharField(
        max_length=20,
        choices=Scope.choices,
        default=Scope.COMPANY,
        db_index=True,
    )
    description = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Permission"
        verbose_name_plural = "Permissions"
        ordering = ["scope", "code"]

    def __str__(self):
        return f"{self.scope}:{self.code}"


class Role(TimestampedModel):
    """
    A named role containing a set of permissions.
    Roles are either platform-level or company-level.
    """

    class Scope(models.TextChoices):
        PLATFORM = "platform", "Platform"
        COMPANY = "company", "Company"

    code = models.CharField(max_length=100, unique=True, db_index=True)
    name = models.CharField(max_length=200)
    scope = models.CharField(
        max_length=20,
        choices=Scope.choices,
        default=Scope.COMPANY,
        db_index=True,
    )
    description = models.TextField(blank=True, default="")
    is_system_role = models.BooleanField(
        default=False,
        help_text="System roles cannot be deleted or renamed.",
    )
    permissions = models.ManyToManyField(
        Permission,
        through="RolePermission",
        related_name="roles",
        blank=True,
    )

    class Meta:
        verbose_name = "Role"
        verbose_name_plural = "Roles"
        ordering = ["scope", "code"]

    def __str__(self):
        return f"{self.scope}:{self.code}"


class RolePermission(TimestampedModel):
    """
    Through table linking Role ↔ Permission with metadata.
    """

    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )
    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )

    class Meta:
        verbose_name = "Role Permission"
        verbose_name_plural = "Role Permissions"
        unique_together = [("role", "permission")]

    def __str__(self):
        return f"{self.role.code} ← {self.permission.code}"


class UserInvitation(TimestampedModel):
    """
    Represents an invitation for a user to join a company.

    Security: The raw token is sent to the user once via email.
    Only the SHA-256 hash of the token is stored in the database.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"
        REVOKED = "revoked", "Revoked"

    email = models.EmailField(max_length=255, db_index=True)
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invitations",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_invitations",
    )
    token_hash = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text="SHA-256 hash of the invitation token.",
    )
    expires_at = models.DateTimeField(db_index=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accepted_invitations",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "User Invitation"
        verbose_name_plural = "User Invitations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email", "company", "status"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    def __str__(self):
        return f"Invite {self.email} → {self.company} [{self.status}]"

    @property
    def is_expired(self):
        return self.status == self.Status.PENDING and timezone.now() >= self.expires_at

    @property
    def is_valid(self):
        return self.status == self.Status.PENDING and timezone.now() < self.expires_at

    @staticmethod
    def generate_token():
        """Generate a cryptographically secure token and its hash."""
        raw_token = secrets.token_urlsafe(48)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        return raw_token, token_hash

    @staticmethod
    def hash_token(raw_token: str) -> str:
        """Hash a raw token for lookup."""
        return hashlib.sha256(raw_token.encode()).hexdigest()
