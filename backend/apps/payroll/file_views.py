"""
Secure file serving for payroll uploads.

Private files stored under ``media/private/payroll/<company_id>/``
are NOT directly served by nginx (``internal`` directive).  Instead,
this view authenticates the request, verifies company ownership,
and returns an ``X-Accel-Redirect`` header so nginx streams the file.

In development (DEBUG=True) the file is served directly by Django.

Security:
  - JWT authentication required.
  - Only members of the owning company can download.
  - Audit event logged for every download.
  - TODO: integrate malware/virus scanning for uploaded files
          (ClamAV or third-party service) before processing.
"""
import mimetypes

from django.conf import settings
from django.http import FileResponse, HttpResponseNotFound
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.access.permissions import IsCompanyMember
from apps.common.audit import log_audit_event

from .models import UploadBatch


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsCompanyMember])
def serve_private_file(request, batch_id, field="file"):
    """
    Securely serve an UploadBatch file (original upload or error report).

    URL: /api/v1/payroll/upload-batches/<batch_id>/download/
         /api/v1/payroll/upload-batches/<batch_id>/download-errors/
    """
    try:
        batch = UploadBatch.objects.select_related("company").get(
            pk=batch_id,
            company=request.user.company,
        )
    except UploadBatch.DoesNotExist:
        return HttpResponseNotFound({"detail": "Batch not found."})

    file_field = batch.file if field == "file" else batch.error_report
    if not file_field:
        return HttpResponseNotFound(
            {"detail": f"No {field} available for this batch."}
        )

    log_audit_event(
        action=f"upload_batch_{field}_downloaded",
        category="data",
        actor=request.user,
        target_type="UploadBatch",
        target_id=str(batch.pk),
        company=batch.company,
        request=request,
        metadata={"field": field},
    )

    if settings.DEBUG:
        # Development: serve directly from Django
        content_type, _ = mimetypes.guess_type(file_field.name)
        return FileResponse(
            file_field.open("rb"),
            content_type=content_type or "application/octet-stream",
            as_attachment=True,
            filename=file_field.name.split("/")[-1],
        )

    # Production: X-Accel-Redirect lets nginx stream the file
    from django.http import HttpResponse
    response = HttpResponse()
    response["Content-Type"] = ""
    response["X-Accel-Redirect"] = f"/media/{file_field.name}"
    response["Content-Disposition"] = (
        f'attachment; filename="{file_field.name.split("/")[-1]}"'
    )
    return response
