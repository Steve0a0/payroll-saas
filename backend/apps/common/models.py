"""
Common models — abstract bases and infrastructure models.
"""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class TimestampedModel(models.Model):
    """Abstract base model with created/updated timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class AppHeartbeatLog(TimestampedModel):
    """
    Infrastructure model to validate DB writes.
    Used for health checks and monitoring.
    """

    service = models.CharField(max_length=100)
    status = models.CharField(max_length=20, default="ok")
    message = models.TextField(blank=True, default="")
    response_time_ms = models.FloatField(null=True, blank=True)

    class Meta:
        verbose_name = "App Heartbeat Log"
        verbose_name_plural = "App Heartbeat Logs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.service} — {self.status} @ {self.created_at}"


class AuditLog(TimestampedModel):
    """
    Immutable audit trail for security-relevant events.
    """

    class Category(models.TextChoices):
        AUTH = "auth", "Authentication"
        USER = "user", "User Management"
        COMPANY = "company", "Company Management"
        DATA = "data", "Data Change"
        SYSTEM = "system", "System"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.SYSTEM,
        db_index=True,
    )
    target_type = models.CharField(max_length=100, blank=True, default="")
    target_id = models.UUIDField(null=True, blank=True)
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["company", "created_at"]),
        ]

    def __str__(self):
        actor_str = self.actor.email if self.actor else "system"
        return f"[{self.category}] {actor_str} → {self.action} @ {self.created_at}"
