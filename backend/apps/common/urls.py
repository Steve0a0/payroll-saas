"""
Health check URL routes — mounted at /health/.
"""
from django.urls import path

from apps.common.views import health_live, health_ready, health_combined

urlpatterns = [
    path("live/", health_live, name="health-live"),
    path("ready/", health_ready, name="health-ready"),
    path("", health_combined, name="health-combined"),
]
