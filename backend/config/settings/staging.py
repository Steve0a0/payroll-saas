"""
Staging settings — mirrors production as closely as possible.
"""
from .base import *  # noqa: F401, F403

# ---------------------------------------------------------------------------
# Debug — MUST be False
# ---------------------------------------------------------------------------
DEBUG = False

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600  # 1 hour in staging (shorter than production)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False

# ---------------------------------------------------------------------------
# Allowed hosts — must be explicit
# ---------------------------------------------------------------------------
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")  # noqa: F405
assert ALLOWED_HOSTS and "*" not in ALLOWED_HOSTS, (
    "DJANGO_ALLOWED_HOSTS must be set explicitly in staging."
)

# ---------------------------------------------------------------------------
# CORS — must be explicit
# ---------------------------------------------------------------------------
CORS_ALLOW_ALL_ORIGINS = False
assert CORS_ALLOWED_ORIGINS, (  # noqa: F405
    "DJANGO_CORS_ALLOWED_ORIGINS must be set explicitly in staging."
)

# ---------------------------------------------------------------------------
# Database — use DATABASE_URL or component vars (already in base)
# ---------------------------------------------------------------------------
DATABASES["default"]["CONN_MAX_AGE"] = env_int("DB_CONN_MAX_AGE", 600)  # noqa: F405

# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------
STATICFILES_STORAGE = "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"

# ---------------------------------------------------------------------------
# Logging — structured JSON, less verbose
# ---------------------------------------------------------------------------
LOG_LEVEL = env("LOG_LEVEL", "INFO")  # noqa: F405
LOGGING["root"]["level"] = LOG_LEVEL  # noqa: F405

# Use JSON formatter for structured log aggregation
try:
    import pythonjsonlogger  # noqa: F401
    LOGGING["handlers"]["console"]["formatter"] = "json"  # noqa: F405
except ImportError:
    pass  # Fall back to verbose text if python-json-logger not installed

# ---------------------------------------------------------------------------
# Sentry
# ---------------------------------------------------------------------------
if SENTRY_DSN:  # noqa: F405
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.celery import CeleryIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,  # noqa: F405
        integrations=[DjangoIntegration(), CeleryIntegration()],
        traces_sample_rate=0.2,
        send_default_pii=False,
        environment="staging",
    )

# ---------------------------------------------------------------------------
# API Docs — available in staging for QA
# ---------------------------------------------------------------------------
# Swagger/Redoc remain accessible in staging

# ---------------------------------------------------------------------------
# Email — use real backend or mailhog in staging
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env(  # noqa: F405
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",
)
