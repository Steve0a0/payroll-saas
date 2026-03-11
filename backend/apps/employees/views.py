"""
API views for the employees app.
"""
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.access.permissions import IsCompanyMember, IsCompanyAdmin
from apps.companies.mixins import CompanyScopedMixin
from apps.companies.utils import get_request_company

from .filters import EmployeeFilter
from .models import (
    Department,
    Designation,
    Employee,
    EmployeeBankDetail,
    EmployeeDocument,
    EmployeeStatutoryDetail,
    Grade,
    Location,
)
from .serializers import (
    DepartmentListSerializer,
    DepartmentSerializer,
    DesignationSerializer,
    EmployeeBankDetailSerializer,
    EmployeeDocumentSerializer,
    EmployeeListSerializer,
    EmployeeSerializer,
    EmployeeStatutoryDetailSerializer,
    GradeSerializer,
    LocationSerializer,
)
from .services import get_departments_for_company, get_org_chart


# ---------------------------------------------------------------------------
# Permission helpers — read for all members, write for admin
# ---------------------------------------------------------------------------
class ReadAnyWriteAdmin:
    """Mixin that returns IsCompanyMember for safe methods, IsCompanyAdmin for writes."""

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated(), IsCompanyMember()]
        return [IsAuthenticated(), IsCompanyAdmin()]


# ---------------------------------------------------------------------------
# Department CRUD
# ---------------------------------------------------------------------------
class DepartmentViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    """CRUD for company departments."""

    queryset = Department.objects.all()
    filterset_fields = ["is_active"]

    def get_serializer_class(self):
        if self.action == "list":
            return DepartmentListSerializer
        return DepartmentSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            from django.db.models import Count
            qs = qs.annotate(employee_count=Count("employees"))
        return qs


# ---------------------------------------------------------------------------
# Designation CRUD
# ---------------------------------------------------------------------------
class DesignationViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = DesignationSerializer
    queryset = Designation.objects.all()
    filterset_fields = ["is_active"]


# ---------------------------------------------------------------------------
# Grade CRUD
# ---------------------------------------------------------------------------
class GradeViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = GradeSerializer
    queryset = Grade.objects.all()
    filterset_fields = ["is_active"]


# ---------------------------------------------------------------------------
# Location CRUD
# ---------------------------------------------------------------------------
class LocationViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = LocationSerializer
    queryset = Location.objects.all()
    filterset_fields = ["is_active"]


# ---------------------------------------------------------------------------
# Employee CRUD
# ---------------------------------------------------------------------------
class EmployeeViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    """Full CRUD for employees with nested statutory & bank details."""

    queryset = Employee.objects.all()
    filterset_class = EmployeeFilter

    def get_serializer_class(self):
        if self.action == "list":
            return EmployeeListSerializer
        return EmployeeSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.select_related(
            "department", "designation", "grade", "location", "reporting_manager",
        )

    # ---------- Custom actions ----------

    @action(detail=False, methods=["get"], url_path="org-chart")
    def org_chart(self, request):
        """Return flat org-chart data for the company."""
        company = get_request_company(request)
        data = get_org_chart(company)
        return Response(data)

    @action(detail=True, methods=["post"], url_path="change-status",
            permission_classes=[IsAuthenticated, IsCompanyAdmin])
    def change_status(self, request, pk=None):
        """Change employee status (activate, suspend, terminate, etc.)."""
        employee = self.get_object()
        new_status = request.data.get("status")
        if new_status not in dict(Employee.Status.choices):
            return Response(
                {"detail": f"Invalid status: {new_status}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from .services import update_employee_status
        employee = update_employee_status(
            employee=employee,
            new_status=new_status,
            actor=request.user,
            request=request,
        )
        return Response(EmployeeSerializer(employee).data)

    @action(detail=True, methods=["post"], url_path="exit",
            permission_classes=[IsAuthenticated, IsCompanyAdmin])
    def exit_employee(self, request, pk=None):
        """
        Full employee exit: sets date_of_exit, terminates status,
        closes open salary assignments, creates audit trail.
        """
        employee = self.get_object()
        date_of_exit = request.data.get("date_of_exit")
        reason = request.data.get("reason", "")
        if not date_of_exit:
            return Response(
                {"detail": "date_of_exit is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from datetime import date as date_type
        try:
            from django.utils.dateparse import parse_date
            exit_date = parse_date(date_of_exit)
            if exit_date is None:
                raise ValueError
        except (ValueError, TypeError):
            return Response(
                {"detail": "Invalid date format. Use YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from django.core.exceptions import ValidationError as DjangoValidationError
        from .services import exit_employee as exit_emp_svc
        try:
            employee = exit_emp_svc(
                employee=employee,
                date_of_exit=exit_date,
                reason=reason,
                actor=request.user,
                request=request,
            )
        except DjangoValidationError as e:
            return Response({"detail": str(e.message)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EmployeeSerializer(employee).data)


# ---------------------------------------------------------------------------
# Employee Bank Details (nested under employee)
# ---------------------------------------------------------------------------
class EmployeeBankDetailViewSet(viewsets.ModelViewSet):
    """CRUD for an employee's bank accounts."""

    serializer_class = EmployeeBankDetailSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated(), IsCompanyMember()]
        return [IsAuthenticated(), IsCompanyAdmin()]

    def get_queryset(self):
        return EmployeeBankDetail.objects.filter(
            employee_id=self.kwargs["employee_pk"],
            employee__company=get_request_company(self.request),
        )

    def perform_create(self, serializer):
        employee = Employee.objects.get(
            pk=self.kwargs["employee_pk"],
            company=get_request_company(self.request),
        )
        serializer.save(employee=employee)


# ---------------------------------------------------------------------------
# Employee Statutory Details (nested under employee)
# ---------------------------------------------------------------------------
class EmployeeStatutoryDetailView(generics.RetrieveUpdateAPIView):
    """Get/update statutory details for an employee.

    GET  — returns existing record, or empty placeholder (no DB side-effect).
    PATCH/PUT — upserts (creates if missing, updates if exists).
    """

    serializer_class = EmployeeStatutoryDetailSerializer

    def get_permissions(self):
        return [IsAuthenticated(), IsCompanyAdmin()]

    def _get_employee(self):
        return Employee.objects.get(
            pk=self.kwargs["employee_pk"],
            company=get_request_company(self.request),
        )

    def get_object(self):
        employee = self._get_employee()
        try:
            return EmployeeStatutoryDetail.objects.get(employee=employee)
        except EmployeeStatutoryDetail.DoesNotExist:
            # For write methods, create on demand
            if self.request.method in ("PUT", "PATCH"):
                return EmployeeStatutoryDetail.objects.create(employee=employee)
            # For GET: return an unsaved instance (no DB side-effect)
            return EmployeeStatutoryDetail(employee=employee)


# ---------------------------------------------------------------------------
# Employee Documents (nested under employee)
# ---------------------------------------------------------------------------
class EmployeeDocumentViewSet(viewsets.ModelViewSet):
    """CRUD for employee documents / attachments."""

    serializer_class = EmployeeDocumentSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated(), IsCompanyMember()]
        return [IsAuthenticated(), IsCompanyAdmin()]

    def get_queryset(self):
        return EmployeeDocument.objects.filter(
            employee_id=self.kwargs["employee_pk"],
            employee__company=get_request_company(self.request),
        )

    def perform_create(self, serializer):
        employee = Employee.objects.get(
            pk=self.kwargs["employee_pk"],
            company=get_request_company(self.request),
        )
        serializer.save(employee=employee, uploaded_by=self.request.user)
