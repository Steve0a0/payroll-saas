"""
Custom User model — email-based authentication with company/tenant awareness.
"""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.common.models import TimestampedModel
from apps.accounts.managers import UserManager


class User(AbstractBaseUser, PermissionsMixin, TimestampedModel):
    """
    Custom user model.
    - Uses email as the login identifier (no username).
    - Linked to a Company for tenant scoping.
    - user_scope distinguishes platform admins from company users.
    - role FK links to the Role model for RBAC.
    """

    class Scope(models.TextChoices):
        PLATFORM = "platform", "Platform"
        COMPANY = "company", "Company"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INVITED = "invited", "Invited"
        DISABLED = "disabled", "Disabled"
        LOCKED = "locked", "Locked"

    email = models.EmailField(unique=True, max_length=255)
    first_name = models.CharField(max_length=150, blank=True, default="")
    last_name = models.CharField(max_length=150, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="users",
        null=True,
        blank=True,
        help_text="Null for platform-level users.",
    )
    user_scope = models.CharField(
        max_length=20,
        choices=Scope.choices,
        default=Scope.COMPANY,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    role = models.ForeignKey(
        "access.Role",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        help_text="Primary role assignment for RBAC.",
    )

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)

    # Lifecycle timestamps
    disabled_at = models.DateTimeField(null=True, blank=True)
    disabled_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disabled_users",
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []  # email & password are required by default

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email

    @property
    def is_platform_user(self):
        return self.user_scope == self.Scope.PLATFORM

    @property
    def is_company_user(self):
        return self.user_scope == self.Scope.COMPANY

    @property
    def is_company_admin(self):
        return self.role and self.role.code == "company_admin"
