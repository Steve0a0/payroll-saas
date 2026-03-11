"""
Production settings — maximum security, no debug, structured logging.
"""
from .base import *  # noqa: F401, F403

# ---------------------------------------------------------------------------
# Debug — MUST be False
# ---------------------------------------------------------------------------
DEBUG = False

# ---------------------------------------------------------------------------
# Secret key — must be set
# ---------------------------------------------------------------------------
assert SECRET_KEY and SECRET_KEY != "CHANGE-ME-IN-PRODUCTION", (  # noqa: F405
    "DJANGO_SECRET_KEY must be set to a strong random value in production."
)

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# ---------------------------------------------------------------------------
# Allowed hosts — must be explicit
# ---------------------------------------------------------------------------
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")  # noqa: F405
assert ALLOWED_HOSTS and "*" not in ALLOWED_HOSTS, (
    "DJANGO_ALLOWED_HOSTS must be set explicitly in production."
)

# ---------------------------------------------------------------------------
# CORS — must be explicit, no wildcards
# ---------------------------------------------------------------------------
CORS_ALLOW_ALL_ORIGINS = False
assert CORS_ALLOWED_ORIGINS, (  # noqa: F405
    "DJANGO_CORS_ALLOWED_ORIGINS must be set explicitly in production."
)

# ---------------------------------------------------------------------------
# Database — connection pooling
# ---------------------------------------------------------------------------
DATABASES["default"]["CONN_MAX_AGE"] = env_int("DB_CONN_MAX_AGE", 600)  # noqa: F405

# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------
STATICFILES_STORAGE = "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"

# ---------------------------------------------------------------------------
# REST Framework — JSON only, no browsable API
# ---------------------------------------------------------------------------
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [  # noqa: F405
    "rest_framework.renderers.JSONRenderer",
]

# ---------------------------------------------------------------------------
# Logging — JSON structured
# ---------------------------------------------------------------------------
LOG_LEVEL = env("LOG_LEVEL", "WARNING")  # noqa: F405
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
        traces_sample_rate=0.1,
        send_default_pii=False,
        environment="production",
    )

# ---------------------------------------------------------------------------
# API Docs — disabled in production
# ---------------------------------------------------------------------------
SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"] = [  # noqa: F405
    "rest_framework.permissions.IsAdminUser",
]

# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env(  # noqa: F405
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend",
)
