"""
API views for the compensation app.
"""
from decimal import Decimal

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import IsCompanyAdmin, IsCompanyMember
from apps.companies.mixins import CompanyScopedMixin
from apps.companies.utils import get_request_company
from apps.employees.models import Employee

from .models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)
from .serializers import (
    EmployeeSalaryAssignmentSerializer,
    EmployeeSalaryAssignmentWriteSerializer,
    SalaryComponentListSerializer,
    SalaryComponentSerializer,
    SalaryPreviewRequestSerializer,
    SalaryStructureLineSerializer,
    SalaryStructureListSerializer,
    SalaryStructureSerializer,
    SalaryStructureWriteSerializer,
)
from .services import (
    assign_salary_structure,
    close_salary_assignment,
    compute_salary_breakdown,
    get_assignment_history,
    get_current_assignment,
)


# ---------------------------------------------------------------------------
# Permission helpers
# ---------------------------------------------------------------------------
class ReadAnyWriteAdmin:
    """Mixin: read for all members, write for admin."""

    def get_permissions(self):
        if self.action in ("list", "retrieve", "list_lines"):
            return [IsAuthenticated(), IsCompanyMember()]
        return [IsAuthenticated(), IsCompanyAdmin()]


# ---------------------------------------------------------------------------
# Salary Component CRUD
# ---------------------------------------------------------------------------
class SalaryComponentViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = SalaryComponent.objects.all()
    filterset_fields = ["component_type", "category", "is_active"]

    def get_serializer_class(self):
        if self.action == "list":
            return SalaryComponentListSerializer
        return SalaryComponentSerializer


# ---------------------------------------------------------------------------
# Salary Structure CRUD
# ---------------------------------------------------------------------------
class SalaryStructureViewSet(ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = SalaryStructure.objects.all()
    filterset_fields = ["is_active"]

    def get_serializer_class(self):
        if self.action == "list":
            return SalaryStructureListSerializer
        if self.action in ("create", "update", "partial_update"):
            return SalaryStructureWriteSerializer
        return SalaryStructureSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            from django.db.models import Count
            qs = qs.annotate(line_count=Count("lines"))
        elif self.action == "retrieve":
            qs = qs.prefetch_related("lines__component")
        return qs

    def perform_create(self, serializer):
        company = get_request_company(self.request)
        serializer.save(company=company, created_by=self.request.user)

    @action(detail=True, methods=["get"], url_path="lines")
    def list_lines(self, request, pk=None):
        """List all lines of a salary structure."""
        structure = self.get_object()
        lines = SalaryStructureLine.objects.filter(
            structure=structure,
        ).select_related("component").order_by("sort_order")
        serializer = SalaryStructureLineSerializer(lines, many=True)
        return Response(serializer.data)


# ---------------------------------------------------------------------------
# Salary Preview (no persistence)
# ---------------------------------------------------------------------------
class SalaryPreviewView(APIView):
    """
    POST: Given a structure_id and annual_ctc, return the full breakdown.
    No side-effects — purely a calculator.
    """

    permission_classes = [IsAuthenticated, IsCompanyMember]

    def post(self, request):
        ser = SalaryPreviewRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        company = get_request_company(request)
        try:
            structure = SalaryStructure.objects.get(
                pk=ser.validated_data["structure_id"],
                company=company,
            )
        except SalaryStructure.DoesNotExist:
            return Response(
                {"detail": "Salary structure not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        breakdown = compute_salary_breakdown(
            structure=structure,
            annual_ctc=ser.validated_data["annual_ctc"],
        )
        breakdown["structure_id"] = str(structure.pk)
        breakdown["structure_name"] = structure.name
        return Response(breakdown)


# ---------------------------------------------------------------------------
# Employee Salary Assignment
# ---------------------------------------------------------------------------
class EmployeeSalaryAssignmentViewSet(viewsets.ViewSet):
    """
    Manage salary assignments for an employee.
    Nested under /employees/<employee_pk>/salary-assignments/
    """

    permission_classes = [IsAuthenticated, IsCompanyMember]

    def _get_employee(self, request, employee_pk):
        company = get_request_company(request)
        return Employee.objects.get(pk=employee_pk, company=company)

    def list(self, request, employee_pk=None):
        """Full assignment history for the employee."""
        employee = self._get_employee(request, employee_pk)
        assignments = get_assignment_history(employee)
        serializer = EmployeeSalaryAssignmentSerializer(assignments, many=True)
        return Response(serializer.data)

    def create(self, request, employee_pk=None):
        """Create a new salary assignment (admin only)."""
        # Permission check — require admin for writes
        if not IsCompanyAdmin().has_permission(request, self):
            return Response(
                {"detail": "Only company admins can create salary assignments."},
                status=status.HTTP_403_FORBIDDEN,
            )

        employee = self._get_employee(request, employee_pk)
        ser = EmployeeSalaryAssignmentWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        company = get_request_company(request)
        try:
            structure = SalaryStructure.objects.get(
                pk=ser.validated_data["structure"],
                company=company,
            )
        except SalaryStructure.DoesNotExist:
            return Response(
                {"detail": "Salary structure not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        assignment = assign_salary_structure(
            employee=employee,
            structure=structure,
            annual_ctc=ser.validated_data["annual_ctc"],
            effective_from=ser.validated_data["effective_from"],
            effective_to=ser.validated_data.get("effective_to"),
            reason=ser.validated_data.get("reason", ""),
            approved_by=request.user,
            actor=request.user,
            request=request,
        )

        return Response(
            EmployeeSalaryAssignmentSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, employee_pk=None, pk=None):
        """Get a single assignment detail + breakdown."""
        employee = self._get_employee(request, employee_pk)
        assignment = EmployeeSalaryAssignment.objects.select_related(
            "structure",
        ).get(pk=pk, employee=employee)

        data = EmployeeSalaryAssignmentSerializer(assignment).data
        # Include computed breakdown
        data["breakdown"] = compute_salary_breakdown(
            structure=assignment.structure,
            annual_ctc=assignment.annual_ctc,
        )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="current")
    def current(self, request, employee_pk=None):
        """Get the currently effective salary assignment."""
        employee = self._get_employee(request, employee_pk)
        assignment = get_current_assignment(employee)
        if not assignment:
            return Response(
                {"detail": "No active salary assignment found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        data = EmployeeSalaryAssignmentSerializer(assignment).data
        data["breakdown"] = compute_salary_breakdown(
            structure=assignment.structure,
            annual_ctc=assignment.annual_ctc,
        )
        return Response(data)

    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, employee_pk=None, pk=None):
        """Explicitly close/deactivate a salary assignment."""
        if not IsCompanyAdmin().has_permission(request, self):
            return Response(
                {"detail": "Only company admins can close salary assignments."},
                status=status.HTTP_403_FORBIDDEN,
            )
        employee = self._get_employee(request, employee_pk)
        try:
            assignment = EmployeeSalaryAssignment.objects.get(
                pk=pk, employee=employee, is_active=True,
            )
        except EmployeeSalaryAssignment.DoesNotExist:
            return Response(
                {"detail": "Active assignment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        from datetime import date
        from django.utils.dateparse import parse_date
        effective_to = request.data.get("effective_to")
        close_date = parse_date(effective_to) if effective_to else date.today()
        assignment = close_salary_assignment(
            assignment=assignment,
            effective_to=close_date,
            actor=request.user,
            request=request,
        )
        return Response(EmployeeSalaryAssignmentSerializer(assignment).data)
