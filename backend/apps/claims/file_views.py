"""
File-serving views for private claim attachments.

In DEBUG mode: serves the file directly via Django FileResponse.
In production: uses X-Accel-Redirect so Nginx serves the file.
"""

from django.conf import settings
from django.http import FileResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.access.permissions import IsCompanyMember
from apps.common.audit import log_audit_event

from .models import ClaimAttachment


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsCompanyMember])
def serve_claim_attachment(request, claim_id, attachment_id):
    """
    Secure download endpoint for a claim attachment.
    Company ownership is enforced.
    """
    try:
        attachment = ClaimAttachment.objects.select_related(
            "claim", "company",
        ).get(
            pk=attachment_id,
            claim_id=claim_id,
            company=request.user.company,
        )
    except ClaimAttachment.DoesNotExist:
        return Response({"detail": "Attachment not found."}, status=404)

    log_audit_event(
        action="claim.attachment_downloaded",
        category="claims",
        actor=request.user,
        target_type="ClaimAttachment",
        target_id=str(attachment.pk),
        company=attachment.company,
        request=request,
        metadata={
            "filename": attachment.original_filename,
            "claim_id": str(claim_id),
        },
    )

    if settings.DEBUG:
        file_path = attachment.file.path
        return FileResponse(
            open(file_path, "rb"),
            as_attachment=True,
            filename=attachment.original_filename,
        )

    # Production: X-Accel-Redirect for Nginx
    redirect_path = f"/media/{attachment.file.name}"
    response = Response(status=200)
    response["X-Accel-Redirect"] = redirect_path
    response["Content-Disposition"] = (
        f'attachment; filename="{attachment.original_filename}"'
    )
    content_type = attachment.content_type or "application/octet-stream"
    response["Content-Type"] = content_type
    return response
