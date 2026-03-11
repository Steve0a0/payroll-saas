"""
Health check and system views.
"""
import time
import logging

from django.db import connection
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def _safe_error_detail(exc: Exception) -> str:
    """
    Return error detail for health checks.
    In local/ci environments, return full exception message for debugging.
    In staging/production, return a generic message to avoid leaking internals.
    """
    if settings.APP_ENV in ("local", "ci"):
        return str(exc)
    return "Service unavailable"


def _check_database() -> dict:
    """Check database connectivity."""
    try:
        start = time.monotonic()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        elapsed = (time.monotonic() - start) * 1000
        return {"status": "ok", "response_time_ms": round(elapsed, 2)}
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
        return {"status": "error", "detail": _safe_error_detail(exc)}


def _check_redis() -> dict:
    """Check Redis connectivity."""
    try:
        import redis as redis_lib

        start = time.monotonic()
        r = redis_lib.from_url(settings.REDIS_URL, socket_timeout=3)
        r.ping()
        elapsed = (time.monotonic() - start) * 1000
        return {"status": "ok", "response_time_ms": round(elapsed, 2)}
    except Exception as exc:
        logger.error("Redis health check failed: %s", exc)
        return {"status": "error", "detail": _safe_error_detail(exc)}


def _check_celery() -> dict:
    """Check Celery broker connectivity (best-effort)."""
    try:
        from config.celery import app

        start = time.monotonic()
        inspector = app.control.inspect(timeout=3.0)
        ping_result = inspector.ping()
        elapsed = (time.monotonic() - start) * 1000
        if ping_result:
            return {"status": "ok", "response_time_ms": round(elapsed, 2)}
        return {"status": "degraded", "detail": "No workers responded to ping"}
    except Exception as exc:
        logger.error("Celery health check failed: %s", exc)
        return {"status": "error", "detail": _safe_error_detail(exc)}


# --------------------------------------------------------------------------
# Health endpoints
# --------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([])
def health_live(request):
    """
    Liveness probe — checks the process is running.
    Does NOT check dependencies.
    """
    return Response(
        {"status": "ok", "service": "backend", "env": settings.APP_ENV},
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([])
def health_ready(request):
    """
    Readiness probe — checks DB, Redis, and optionally Celery.
    Returns 503 if any required dependency is down.
    """
    db_check = _check_database()
    redis_check = _check_redis()
    celery_check = _check_celery()

    checks = {
        "database": db_check,
        "redis": redis_check,
        "celery": celery_check,
    }

    # DB and Redis are required; Celery is best-effort
    required_ok = (
        db_check["status"] == "ok" and redis_check["status"] == "ok"
    )

    overall_status = "ok" if required_ok else "error"
    http_status = status.HTTP_200_OK if required_ok else status.HTTP_503_SERVICE_UNAVAILABLE

    return Response(
        {
            "status": overall_status,
            "service": "backend",
            "env": settings.APP_ENV,
            "checks": checks,
        },
        status=http_status,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([])
def health_combined(request):
    """
    Combined health summary.
    """
    db_check = _check_database()
    redis_check = _check_redis()

    required_ok = (
        db_check["status"] == "ok" and redis_check["status"] == "ok"
    )
    overall_status = "ok" if required_ok else "error"
    http_status = status.HTTP_200_OK if required_ok else status.HTTP_503_SERVICE_UNAVAILABLE

    return Response(
        {
            "status": overall_status,
            "service": "backend",
            "env": settings.APP_ENV,
            "checks": {
                "database": db_check,
                "redis": redis_check,
            },
        },
        status=http_status,
    )


# --------------------------------------------------------------------------
# System API
# --------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([AllowAny])
def system_ping(request):
    """Simple ping endpoint."""
    return Response({"ping": "pong"})


@api_view(["GET"])
@permission_classes([AllowAny])
def system_version(request):
    """Return app version and environment."""
    return Response(
        {
            "version": settings.SPECTACULAR_SETTINGS.get("VERSION", "0.0.0"),
            "env": settings.APP_ENV,
            "service": "backend",
        }
    )
