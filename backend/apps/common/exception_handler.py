"""
Custom DRF exception handler — consistent error response format.
"""
import logging
import re

from django.db import IntegrityError
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

from apps.common.audit import log_audit_event

logger = logging.getLogger(__name__)

# Map DB column names to human-readable labels for IntegrityError messages
_FIELD_LABELS = {
    "employee_id": "Employee ID",
    "code": "code",
    "email": "email",
    "subdomain": "subdomain",
    "name": "name",
}


def _parse_integrity_error(exc):
    """
    Try to parse an IntegrityError into a user-friendly message.
    Returns (field, message) or (None, None).
    """
    msg = str(exc).lower()

    # PostgreSQL unique violation: Key (col)=(val) already exists.
    match = re.search(r'key \(([^)]+)\)=\(([^)]+)\) already exists', msg)
    if match:
        field = match.group(1).split(",")[-1].strip()  # last part of composite key
        label = _FIELD_LABELS.get(field, field.replace("_", " ").title())
        return field, f"A record with this {label} already exists."

    # Generic duplicate / unique constraint
    if "unique" in msg or "duplicate" in msg:
        return None, "A record with these details already exists."

    return None, None


def custom_exception_handler(exc, context):
    """
    Wraps the default DRF exception handler to ensure a consistent
    error response shape:

    {
        "error": {
            "code": "validation_error",
            "message": "...",
            "details": { ... }   // optional
        }
    }
    """
    response = exception_handler(exc, context)

    if response is None:
        # Handle IntegrityError as a 400 rather than 500
        if isinstance(exc, IntegrityError):
            field, message = _parse_integrity_error(exc)
            if message:
                logger.warning("IntegrityError treated as validation: %s", exc)
                error_body = {
                    "error": {
                        "code": "validation_error",
                        "message": "Validation failed.",
                        "details": {
                            field or "non_field_errors": [message],
                        },
                    }
                }
                return Response(error_body, status=status.HTTP_400_BAD_REQUEST)

        # Unhandled exception — log and return 500
        logger.exception("Unhandled exception: %s", exc)
        return Response(
            {
                "error": {
                    "code": "server_error",
                    "message": "An unexpected error occurred.",
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # Map status codes to error codes
    code_map = {
        400: "bad_request",
        401: "not_authenticated",
        403: "permission_denied",
        404: "not_found",
        405: "method_not_allowed",
        429: "throttled",
    }

    error_code = code_map.get(response.status_code, "error")

    # Audit-log permission-denied (403) responses
    if response.status_code == 403:
        request = context.get("request")
        user = getattr(request, "user", None) if request else None
        view = context.get("view")
        view_name = type(view).__name__ if view else "unknown"
        action_name = getattr(view, "action", None) or request.method if request else "unknown"
        log_audit_event(
            action="permission_denied",
            category="auth",
            actor=user if (user and getattr(user, "is_authenticated", False)) else None,
            target_type=view_name,
            company=getattr(user, "company", None) if user else None,
            request=request,
            metadata={
                "view": view_name,
                "action": action_name,
                "method": request.method if request else "unknown",
                "path": request.get_full_path() if request else "unknown",
            },
        )

    # Build error body
    if isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])
        details = None
    elif isinstance(response.data, dict):
        # Validation errors — field: [errors]
        message = "Validation failed."
        details = response.data
    elif isinstance(response.data, list):
        message = " ".join(str(item) for item in response.data)
        details = None
    else:
        message = str(response.data)
        details = None

    error_body = {
        "error": {
            "code": error_code,
            "message": message,
        }
    }
    if details:
        error_body["error"]["details"] = details

    response.data = error_body
    return response
