"""
API views for the payroll app.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.access.permissions import IsCompanyAdmin, IsCompanyMember
from apps.common.audit import log_audit_event
from apps.companies.mixins import CompanyScopedMixin

from .models import PayPeriod, PayPeriodStatus, PayrollCalendar
from .serializers import (
    GeneratePeriodsSerializer,
    PayPeriodListSerializer,
    PayPeriodSerializer,
    PayrollCalendarSerializer,
    PayrollCalendarWriteSerializer,
    PeriodActionSerializer,
)
from .services import (
    TransitionError,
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
