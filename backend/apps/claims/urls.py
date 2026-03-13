"""
URL configuration for the Claims & Reimbursements app.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .file_views import serve_claim_attachment
from .views import ClaimTypeViewSet, ClaimViewSet

router = DefaultRouter()
router.register("claim-types", ClaimTypeViewSet, basename="claimtype")
router.register("claims", ClaimViewSet, basename="claim")

urlpatterns = [
    path("", include(router.urls)),
    # Secure attachment download endpoint
    path(
        "claims/<uuid:claim_id>/attachments/<uuid:attachment_id>/download/",
        serve_claim_attachment,
        name="claim-attachment-download",
    ),
]
