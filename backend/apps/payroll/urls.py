"""
URL configuration for the payroll app.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .file_views import serve_private_file
from .views import (
    AttendanceInputViewSet,
    PayPeriodViewSet,
    PayrollCalendarViewSet,
    UploadBatchViewSet,
    VariableInputViewSet,
)

router = DefaultRouter()
router.register("calendars", PayrollCalendarViewSet, basename="payrollcalendar")
router.register("periods", PayPeriodViewSet, basename="payperiod")
router.register(
    "attendance-inputs",
    AttendanceInputViewSet,
    basename="attendanceinput",
)
router.register(
    "variable-inputs",
    VariableInputViewSet,
    basename="variableinput",
)
router.register(
    "upload-batches",
    UploadBatchViewSet,
    basename="uploadbatch",
)

urlpatterns = [
    path("", include(router.urls)),
    path(
        "upload-batches/<uuid:batch_id>/download/",
        serve_private_file,
        {"field": "file"},
        name="upload-batch-download",
    ),
    path(
        "upload-batches/<uuid:batch_id>/download-errors/",
        serve_private_file,
        {"field": "error_report"},
        name="upload-batch-download-errors",
    ),
]
