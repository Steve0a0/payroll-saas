"""
API v1 URL routes for common app — mounted at /api/v1/.
"""
from django.urls import path

from apps.common.views import system_ping, system_version

urlpatterns = [
    path("system/ping/", system_ping, name="system-ping"),
    path("system/version/", system_version, name="system-version"),
]
