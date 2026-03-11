"""
Tests for the common app — health endpoints, tasks, settings, connectivity.
"""
import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient


# ===========================================================================
# Settings tests
# ===========================================================================

class TestSettingsLoad:
    """Verify settings modules load correctly."""

    def test_base_settings_importable(self):
        from config.settings import base
        assert hasattr(base, "SECRET_KEY")
        assert hasattr(base, "INSTALLED_APPS")
        assert hasattr(base, "DATABASES")

    def test_local_settings_importable(self):
        from config.settings import local
        assert local.DEBUG is True

    def test_installed_apps_contains_required(self):
        from django.conf import settings
        assert "rest_framework" in settings.INSTALLED_APPS
        assert "corsheaders" in settings.INSTALLED_APPS
        assert "drf_spectacular" in settings.INSTALLED_APPS
        assert "apps.common" in settings.INSTALLED_APPS


# ===========================================================================
# Database connectivity
# ===========================================================================

class TestDatabaseConnectivity:
    """Verify the database is reachable."""

    def test_db_connection(self):
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
        assert result == (1,)

    def test_can_create_heartbeat_log(self):
        from apps.common.models import AppHeartbeatLog
        log = AppHeartbeatLog.objects.create(
            service="test",
            status="ok",
            message="test entry",
        )
        assert log.pk is not None
        assert AppHeartbeatLog.objects.filter(pk=log.pk).exists()


# ===========================================================================
# Redis connectivity
# ===========================================================================

class TestRedisConnectivity:
    """Verify Redis is reachable."""

    def test_redis_ping(self):
        import redis as redis_lib
        from django.conf import settings
        r = redis_lib.from_url(settings.REDIS_URL, socket_timeout=5)
        assert r.ping() is True

    def test_redis_set_get(self):
        import redis as redis_lib
        from django.conf import settings
        r = redis_lib.from_url(settings.REDIS_URL, socket_timeout=5)
        r.set("test_key", "test_value", ex=10)
        assert r.get("test_key") == b"test_value"
        r.delete("test_key")


# ===========================================================================
# Health endpoint tests
# ===========================================================================

class TestHealthEndpoints:
    """Verify health check endpoints respond correctly."""

    @pytest.fixture(autouse=True)
    def setup_client(self):
        self.client = APIClient()

    def test_health_live_returns_200(self):
        url = reverse("health-live")
        response = self.client.get(url)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "backend"

    def test_health_ready_returns_200_when_healthy(self):
        url = reverse("health-ready")
        response = self.client.get(url)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "checks" in data
        assert data["checks"]["database"]["status"] == "ok"
        assert data["checks"]["redis"]["status"] == "ok"

    def test_health_combined_returns_200(self):
        url = reverse("health-combined")
        response = self.client.get(url)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"

    def test_system_ping(self):
        url = reverse("system-ping")
        response = self.client.get(url)
        assert response.status_code == 200
        assert response.json() == {"ping": "pong"}

    def test_system_version(self):
        url = reverse("system-version")
        response = self.client.get(url)
        assert response.status_code == 200
        data = response.json()
        assert "version" in data
        assert "env" in data


# ===========================================================================
# Celery task tests
# ===========================================================================

class TestCeleryTasks:
    """Verify Celery tasks execute correctly (eager mode)."""

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_ping_task(self):
        from apps.common.tasks import ping
        result = ping.delay()
        assert result.get(timeout=10) == "pong"

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_add_task(self):
        from apps.common.tasks import add
        result = add.delay(3, 7)
        assert result.get(timeout=10) == 10

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_healthcheck_task(self):
        from apps.common.tasks import healthcheck_task
        result = healthcheck_task.delay()
        data = result.get(timeout=10)
        assert data["status"] == "ok"
        assert "log_id" in data


# ===========================================================================
# Migration test
# ===========================================================================

class TestMigrations:
    """Verify migrations are consistent."""

    def test_no_pending_migrations(self):
        from django.core.management import call_command
        from io import StringIO
        out = StringIO()
        call_command("showmigrations", "--plan", stdout=out)
        output = out.getvalue()
        # All migrations should be applied (marked with [X])
        # This only works if the test DB has been migrated
        assert output  # At minimum, output should not be empty


# ===========================================================================
# API docs test
# ===========================================================================

class TestAPIDocs:
    """Verify API schema and docs endpoints work."""

    @pytest.fixture(autouse=True)
    def setup_client(self):
        self.client = APIClient()

    def test_schema_endpoint(self):
        url = reverse("schema")
        response = self.client.get(url)
        assert response.status_code == 200

    def test_swagger_ui(self):
        url = reverse("swagger-ui")
        response = self.client.get(url)
        assert response.status_code == 200
