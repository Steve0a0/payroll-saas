"""
API views for the payroll app.

ViewSets:
  - PayrollCalendarViewSet  — calendar CRUD + FY generation
  - PayPeriodViewSet        — read-only periods + lock/unlock/close
  - AttendanceInputViewSet  — manual CRUD + bulk upsert
  - VariableInputViewSet    — manual CRUD + bulk upsert
  - UploadBatchViewSet      — CSV upload + history + error details
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.access.permissions import IsCompanyAdmin, IsCompanyMember
from apps.common.audit import log_audit_event
from apps.companies.mixins import CompanyScopedMixin

from .models import (
    AttendanceInput,
    PayPeriod,
    PayPeriodStatus,
    PayrollCalendar,
    UploadBatch,
    UploadType,
    VariableInput,
)
from .serializers import (
    AttendanceInputListSerializer,
    AttendanceInputSerializer,
    AttendanceInputWriteSerializer,
    BulkAttendanceInputSerializer,
    BulkVariableInputSerializer,
    GeneratePeriodsSerializer,
    PayPeriodListSerializer,
    PayPeriodSerializer,
    PayrollCalendarSerializer,
    PayrollCalendarWriteSerializer,
    PeriodActionSerializer,
    UploadBatchCreateSerializer,
    UploadBatchListSerializer,
    UploadBatchSerializer,
    UploadRowErrorSerializer,
    VariableInputListSerializer,
    VariableInputSerializer,
    VariableInputWriteSerializer,
)
from .services import (
    PeriodNotEditableError,
    TransitionError,
    bulk_upsert_attendance,
    bulk_upsert_variable_inputs,
    close_period,
    generate_periods,
    get_available_fy_years,
    get_generated_fy_years,
    lock_period,
    unlock_period,
)


# ---------------------------------------------------------------------------
# Permission helpers
# ---------------------------------------------------------------------------


class ReadAnyWriteAdmin:
    """Mixin: IsCompanyMember for safe methods, IsCompanyAdmin for writes."""

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated(), IsCompanyMember()]
        return [IsAuthenticated(), IsCompanyAdmin()]


# ---------------------------------------------------------------------------
# PayrollCalendar ViewSet
# ---------------------------------------------------------------------------


class PayrollCalendarViewSet(
    ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet
):
    """
    CRUD for payroll calendars + FY period generation.

    Extra actions:
      POST /calendars/{id}/generate-periods/   — generate 12 monthly periods
      GET  /calendars/{id}/available-fy-years/  — list FYs not yet generated
      GET  /calendars/{id}/generated-fy-years/  — list FYs already generated
    """

    queryset = PayrollCalendar.objects.all()
    filterset_fields = ["is_active", "is_default", "period_type"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return PayrollCalendarWriteSerializer
        return PayrollCalendarSerializer

    def perform_create(self, serializer):
        instance = serializer.save(
            company=self.request.user.company,
            created_by=self.request.user,
        )
        log_audit_event(
            action="calendar_created",
            category="data",
            actor=self.request.user,
            target_type="PayrollCalendar",
            target_id=str(instance.pk),
            company=instance.company,
            request=self.request,
            metadata={"code": instance.code, "name": instance.name},
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        log_audit_event(
            action="calendar_updated",
            category="data",
            actor=self.request.user,
            target_type="PayrollCalendar",
            target_id=str(instance.pk),
            company=instance.company,
            request=self.request,
            metadata={"code": instance.code, "name": instance.name},
        )

    def create(self, request, *args, **kwargs):
        """Override to return full read serializer after create."""
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        self.perform_create(ser)
        read_ser = PayrollCalendarSerializer(ser.instance)
        return Response(read_ser.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        """Override to return full read serializer after update."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        ser = self.get_serializer(instance, data=request.data, partial=partial)
        ser.is_valid(raise_exception=True)
        self.perform_update(ser)
        read_ser = PayrollCalendarSerializer(ser.instance)
        return Response(read_ser.data)

    def perform_destroy(self, instance):
        """
        Block deletion when non-OPEN periods exist (LOCKED / CLOSED).
        Audit-log successful deletions.
        """
        non_open = instance.periods.exclude(status=PayPeriodStatus.OPEN)
        if non_open.exists():
            from rest_framework.exceptions import ValidationError

            locked = non_open.filter(status=PayPeriodStatus.LOCKED).count()
            closed = non_open.filter(status=PayPeriodStatus.CLOSED).count()
            raise ValidationError(
                f"Cannot delete calendar '{instance.code}': "
                f"it has {locked} locked and {closed} closed period(s). "
                f"All periods must be OPEN before deletion is allowed."
            )

        # Capture metadata before deletion
        meta = {
            "code": instance.code,
            "name": instance.name,
            "open_periods_deleted": instance.periods.count(),
        }
        cal_pk = str(instance.pk)
        company = instance.company

        instance.delete()

        log_audit_event(
            action="calendar_deleted",
            category="data",
            actor=self.request.user,
            target_type="PayrollCalendar",
            target_id=cal_pk,
            company=company,
            request=self.request,
            metadata=meta,
        )

    # ---------- Generate periods for an FY ----------

    @action(detail=True, methods=["post"], url_path="generate-periods")
    def generate_periods(self, request, pk=None):
        calendar_obj = self.get_object()
        ser = GeneratePeriodsSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        fy_start_year = ser.validated_data["fy_start_year"]

        try:
            periods = generate_periods(
                calendar_obj,
                fy_start_year,
                request=request,
                actor=request.user,
            )
        except ValueError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            PayPeriodListSerializer(periods, many=True).data,
            status=status.HTTP_201_CREATED,
        )

    # ---------- Available FY years ----------

    @action(detail=True, methods=["get"], url_path="available-fy-years")
    def available_fy_years(self, request, pk=None):
        calendar_obj = self.get_object()
        years = get_available_fy_years(calendar_obj)
        return Response({"years": years})

    # ---------- Generated FY years ----------

    @action(detail=True, methods=["get"], url_path="generated-fy-years")
    def generated_fy_years(self, request, pk=None):
        calendar_obj = self.get_object()
        years = get_generated_fy_years(calendar_obj)
        return Response({"years": years})


# ---------------------------------------------------------------------------
# PayPeriod ViewSet
# ---------------------------------------------------------------------------


class PayPeriodViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    """
    Read-only list / retrieve pay periods, plus status-transition actions.

    Query params:
      ?calendar=<uuid>           — filter by calendar
      ?fy_start_year=<int>       — filter by FY start year
      ?status=open|locked|closed — filter by status

    Actions:
      POST /periods/{id}/lock/
      POST /periods/{id}/unlock/
      POST /periods/{id}/close/
    """

    queryset = PayPeriod.objects.select_related(
        "calendar", "locked_by", "closed_by"
    ).all()
    filterset_fields = ["calendar", "fy_start_year", "status"]

    def get_serializer_class(self):
        if self.action == "list":
            return PayPeriodListSerializer
        return PayPeriodSerializer

    # ---------- Lock ----------

    @action(detail=True, methods=["post"], url_path="lock")
    def lock(self, request, pk=None):
        period = self.get_object()
        ser = PeriodActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            period = lock_period(
                period,
                actor=request.user,
                request=request,
                notes=ser.validated_data.get("notes", ""),
            )
        except TransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(PayPeriodSerializer(period).data)

    # ---------- Unlock ----------

    @action(detail=True, methods=["post"], url_path="unlock")
    def unlock(self, request, pk=None):
        period = self.get_object()
        ser = PeriodActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            period = unlock_period(
                period,
                actor=request.user,
                request=request,
                notes=ser.validated_data.get("notes", ""),
            )
        except TransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(PayPeriodSerializer(period).data)

    # ---------- Close ----------

    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None):
        period = self.get_object()
        ser = PeriodActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            period = close_period(
                period,
                actor=request.user,
                request=request,
                notes=ser.validated_data.get("notes", ""),
            )
        except TransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(PayPeriodSerializer(period).data)


# ---------------------------------------------------------------------------
# AttendanceInput ViewSet
# ---------------------------------------------------------------------------


class AttendanceInputViewSet(
    ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet
):
    """
    CRUD for attendance inputs.

    Query params:
      ?pay_period=<uuid>  — filter by period
      ?employee=<uuid>    — filter by employee

    Extra actions:
      POST /attendance-inputs/bulk-upsert/   — bulk upsert rows
    """

    queryset = AttendanceInput.objects.select_related(
        "employee", "pay_period", "uploaded_batch",
    ).all()
    filterset_fields = ["pay_period", "employee", "source"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return AttendanceInputWriteSerializer
        if self.action == "list":
            return AttendanceInputListSerializer
        return AttendanceInputSerializer

    def perform_create(self, serializer):
        instance = serializer.save(
            company=self.request.user.company,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        log_audit_event(
            action="attendance_input_created",
            category="data",
            actor=self.request.user,
            target_type="AttendanceInput",
            target_id=str(instance.pk),
            company=instance.company,
            request=self.request,
            metadata={
                "employee_id": str(instance.employee_id),
                "pay_period_id": str(instance.pay_period_id),
            },
        )

    def perform_update(self, serializer):
        instance = serializer.save(updated_by=self.request.user)
        log_audit_event(
            action="attendance_input_updated",
            category="data",
            actor=self.request.user,
            target_type="AttendanceInput",
            target_id=str(instance.pk),
            company=instance.company,
            request=self.request,
            metadata={
                "employee_id": str(instance.employee_id),
                "pay_period_id": str(instance.pay_period_id),
            },
        )

    def perform_destroy(self, instance):
        if not instance.pay_period.is_editable:
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                "Cannot delete attendance for a non-OPEN period."
            )
        meta = {
            "employee_id": str(instance.employee_id),
            "pay_period_id": str(instance.pay_period_id),
        }
        pk = str(instance.pk)
        company = instance.company
        instance.delete()
        log_audit_event(
            action="attendance_input_deleted",
            category="data",
            actor=self.request.user,
            target_type="AttendanceInput",
            target_id=pk,
            company=company,
            request=self.request,
            metadata=meta,
        )

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        self.perform_create(ser)
        read_ser = AttendanceInputSerializer(ser.instance)
        return Response(read_ser.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        ser = self.get_serializer(
            instance, data=request.data, partial=partial,
        )
        ser.is_valid(raise_exception=True)
        self.perform_update(ser)
        read_ser = AttendanceInputSerializer(ser.instance)
        return Response(read_ser.data)

    # ---------- Bulk upsert ----------

    @action(detail=False, methods=["post"], url_path="bulk-upsert")
    def bulk_upsert(self, request):
        ser = BulkAttendanceInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        pay_period = ser.validated_data["pay_period"]
        rows = ser.validated_data["rows"]

        try:
            result = bulk_upsert_attendance(
                company=request.user.company,
                pay_period=pay_period,
                rows=rows,
                actor=request.user,
                request=request,
            )
        except PeriodNotEditableError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "created": result["created"],
                "updated": result["updated"],
                "total": result["created"] + result["updated"],
            },
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# VariableInput ViewSet
# ---------------------------------------------------------------------------


class VariableInputViewSet(
    ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet
):
    """
    CRUD for variable inputs (earnings / deductions).

    Query params:
      ?pay_period=<uuid>  — filter by period
      ?employee=<uuid>    — filter by employee
      ?component=<uuid>   — filter by component

    Extra actions:
      POST /variable-inputs/bulk-upsert/   — bulk upsert rows
    """

    queryset = VariableInput.objects.select_related(
        "employee", "pay_period", "component", "uploaded_batch",
    ).all()
    filterset_fields = [
        "pay_period", "employee", "component", "source",
    ]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return VariableInputWriteSerializer
        if self.action == "list":
            return VariableInputListSerializer
        return VariableInputSerializer

    def perform_create(self, serializer):
        instance = serializer.save(
            company=self.request.user.company,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        log_audit_event(
            action="variable_input_created",
            category="data",
            actor=self.request.user,
            target_type="VariableInput",
            target_id=str(instance.pk),
            company=instance.company,
            request=self.request,
            metadata={
                "employee_id": str(instance.employee_id),
                "component_id": str(instance.component_id),
                "pay_period_id": str(instance.pay_period_id),
            },
        )

    def perform_update(self, serializer):
        instance = serializer.save(updated_by=self.request.user)
        log_audit_event(
            action="variable_input_updated",
            category="data",
            actor=self.request.user,
            target_type="VariableInput",
            target_id=str(instance.pk),
            company=instance.company,
            request=self.request,
            metadata={
                "employee_id": str(instance.employee_id),
                "component_id": str(instance.component_id),
                "pay_period_id": str(instance.pay_period_id),
            },
        )

    def perform_destroy(self, instance):
        if not instance.pay_period.is_editable:
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                "Cannot delete variable input for a non-OPEN period."
            )
        meta = {
            "employee_id": str(instance.employee_id),
            "component_id": str(instance.component_id),
            "pay_period_id": str(instance.pay_period_id),
        }
        pk = str(instance.pk)
        company = instance.company
        instance.delete()
        log_audit_event(
            action="variable_input_deleted",
            category="data",
            actor=self.request.user,
            target_type="VariableInput",
            target_id=pk,
            company=company,
            request=self.request,
            metadata=meta,
        )

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        self.perform_create(ser)
        read_ser = VariableInputSerializer(ser.instance)
        return Response(read_ser.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        ser = self.get_serializer(
            instance, data=request.data, partial=partial,
        )
        ser.is_valid(raise_exception=True)
        self.perform_update(ser)
        read_ser = VariableInputSerializer(ser.instance)
        return Response(read_ser.data)

    # ---------- Bulk upsert ----------

    @action(detail=False, methods=["post"], url_path="bulk-upsert")
    def bulk_upsert(self, request):
        ser = BulkVariableInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        pay_period = ser.validated_data["pay_period"]
        rows = ser.validated_data["rows"]

        try:
            result = bulk_upsert_variable_inputs(
                company=request.user.company,
                pay_period=pay_period,
                rows=rows,
                actor=request.user,
                request=request,
            )
        except PeriodNotEditableError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "created": result["created"],
                "updated": result["updated"],
                "total": result["created"] + result["updated"],
            },
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# UploadBatch ViewSet
# ---------------------------------------------------------------------------


class UploadBatchViewSet(
    ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ReadOnlyModelViewSet
):
    """
    Upload CSV for attendance / variable inputs, view batch history.

    POST /upload-batches/upload/            — upload CSV
    GET  /upload-batches/                   — list batches
    GET  /upload-batches/{id}/              — batch detail
    GET  /upload-batches/{id}/errors/       — row-level errors

    Query params:
      ?pay_period=<uuid>
      ?upload_type=attendance|variable_input
      ?status=received|validating|failed|partial|imported
    """

    queryset = UploadBatch.objects.select_related(
        "pay_period", "created_by",
    ).all()
    filterset_fields = ["pay_period", "upload_type", "status"]

    def get_serializer_class(self):
        if self.action == "list":
            return UploadBatchListSerializer
        return UploadBatchSerializer

    # ---------- Upload CSV ----------

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        ser = UploadBatchCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        pay_period = ser.validated_data["pay_period"]
        upload_type = ser.validated_data["upload_type"]
        file = ser.validated_data["file"]

        from .imports import (
            create_upload_batch,
            process_attendance_csv,
            process_variable_input_csv,
        )

        batch = create_upload_batch(
            company=request.user.company,
            pay_period=pay_period,
            upload_type=upload_type,
            file=file,
            source="csv",
            actor=request.user,
            request=request,
        )

        if upload_type == UploadType.ATTENDANCE:
            batch = process_attendance_csv(
                batch=batch, actor=request.user, request=request,
            )
        else:
            batch = process_variable_input_csv(
                batch=batch, actor=request.user, request=request,
            )

        # Generate error report if applicable
        if batch.failed_rows > 0:
            from .imports import generate_error_report_csv
            generate_error_report_csv(batch)

        read_ser = UploadBatchSerializer(batch)
        return Response(read_ser.data, status=status.HTTP_201_CREATED)

    # ---------- Row errors ----------

    @action(detail=True, methods=["get"], url_path="errors")
    def errors(self, request, pk=None):
        batch = self.get_object()
        qs = batch.row_errors.order_by("row_number")
        ser = UploadRowErrorSerializer(qs, many=True)
        return Response(ser.data)
