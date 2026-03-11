"""
Local development settings.
"""
from .base import *  # noqa: F401, F403

# ---------------------------------------------------------------------------
# Debug
# ---------------------------------------------------------------------------
DEBUG = True

# ---------------------------------------------------------------------------
# Hosts
# ---------------------------------------------------------------------------
ALLOWED_HOSTS = ["*"]

# ---------------------------------------------------------------------------
# Installed apps — add dev tools
# ---------------------------------------------------------------------------
INSTALLED_APPS += [  # noqa: F405
    "django.contrib.staticfiles",
]
# Remove duplicate if staticfiles already in DJANGO_APPS
INSTALLED_APPS = list(dict.fromkeys(INSTALLED_APPS))

# Debug toolbar — only if installed AND explicitly enabled
# Disabled by default in Docker to avoid health check interference
import os
if os.environ.get("ENABLE_DEBUG_TOOLBAR", "").lower() in ("true", "1"):
    try:
        import debug_toolbar  # noqa: F401
        INSTALLED_APPS.append("debug_toolbar")
        MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # noqa: F405
        INTERNAL_IPS = ["127.0.0.1", "0.0.0.0"]
        DEBUG_TOOLBAR_CONFIG = {
            "SHOW_TOOLBAR_CALLBACK": lambda request: DEBUG,
        }
    except ImportError:
        pass

# ---------------------------------------------------------------------------
# REST Framework — add browsable API in local
# ---------------------------------------------------------------------------
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [  # noqa: F405
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

# ---------------------------------------------------------------------------
# CORS — relaxed for local
# ---------------------------------------------------------------------------
CORS_ALLOW_ALL_ORIGINS = True

# ---------------------------------------------------------------------------
# Email — console backend
# ---------------------------------------------------------------------------
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# ---------------------------------------------------------------------------
# Logging — verbose in local
# ---------------------------------------------------------------------------
LOG_LEVEL = "DEBUG"
LOGGING["root"]["level"] = LOG_LEVEL  # noqa: F405
LOGGING["loggers"]["django"]["level"] = "INFO"  # noqa: F405
LOGGING["loggers"]["apps"]["level"] = "DEBUG"  # noqa: F405

# ---------------------------------------------------------------------------
# Caches — allow fallback to local memory if Redis is not available
# ---------------------------------------------------------------------------
# Keep Redis as default but don't fail hard in local if misconfigured
