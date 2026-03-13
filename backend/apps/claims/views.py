"""
API views for the Claims & Reimbursements app.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.access.permissions import IsCompanyAdmin, IsCompanyMember
from apps.companies.mixins import CompanyScopedMixin
from apps.employees.models import Employee

from .models import Claim, ClaimAttachment, ClaimType
from .permissions import IsClaimApprover
from .serializers import (
    ClaimApproveSerializer,
    ClaimAssignPayPeriodSerializer,
    ClaimAttachmentSerializer,
    ClaimAttachmentUploadSerializer,
    ClaimCancelSerializer,
    ClaimCreateSerializer,
    ClaimDetailSerializer,
    ClaimListSerializer,
    ClaimRejectSerializer,
    ClaimTypeDetailSerializer,
    ClaimTypeListSerializer,
    ClaimTypeWriteSerializer,
    ClaimUpdateSerializer,
)
from .services import (
    approve_claim,
    assign_pay_period,
    cancel_claim,
    ClaimTransitionError,
    create_claim_draft,
    create_claim_type,
    deactivate_claim_type,
    delete_claim_attachment,
    map_claim_to_variable_input,
    mark_claim_paid,
    PayPeriodNotOpenError,
    reject_claim,
    submit_claim,
    update_claim_draft,
    update_claim_type,
    upload_claim_attachment,
)


# ====================================================================
#  Mixins
# ====================================================================

class ReadAnyWriteAdmin:
    """IsCompanyMember for reads, IsCompanyAdmin for writes."""

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated(), IsCompanyMember()]
        return [IsAuthenticated(), IsCompanyAdmin()]


# ====================================================================
#  ClaimType ViewSet
# ====================================================================

class ClaimTypeViewSet(
    ReadAnyWriteAdmin, CompanyScopedMixin, viewsets.ModelViewSet
):
    """
    CRUD for claim types. Read by any company member; write by admin only.
    """
    queryset = ClaimType.objects.all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_serializer_class(self):
        if self.action in ("list",):
            return ClaimTypeListSerializer
        if self.action in ("retrieve",):
            return ClaimTypeDetailSerializer
        return ClaimTypeWriteSerializer

    def perform_create(self, serializer):
        company = self.request.user.company
        actor = self.request.user
        data = serializer.validated_data
        instance = create_claim_type(
            company=company, data=data,
            actor=actor, request=self.request,
        )
        serializer.instance = instance

    def perform_update(self, serializer):
        actor = self.request.user
        data = serializer.validated_data
        instance = update_claim_type(
            instance=serializer.instance, data=data,
            actor=actor, request=self.request,
        )
        serializer.instance = instance

    @action(detail=True, methods=["post"], url_path="deactivate")
    def deactivate(self, request, pk=None):
        instance = self.get_object()
        deactivate_claim_type(
            instance=instance,
            actor=request.user,
            request=request,
        )
        return Response(
            ClaimTypeDetailSerializer(instance).data,
            status=status.HTTP_200_OK,
        )


# ====================================================================
#  Claim ViewSet
# ====================================================================

class ClaimViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    """
    Claim CRUD + lifecycle actions: submit, cancel, approve, reject,
    assign-pay-period, map-to-payroll, mark-paid.

    Permissions:
    - Create/update/submit/cancel: employee (own claims)
    - List/retrieve as employee: own claims only (filtered by queryset)
    - List/retrieve as approver/admin: all company claims
    - Approve/reject/mark-paid/map: approver roles only
    """
    queryset = Claim.objects.select_related(
        "claim_type", "employee", "pay_period",
        "reviewed_by", "variable_input",
    )
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        approver_actions = {
            "approve", "reject", "mark_paid",
            "assign_pay_period", "map_to_payroll",
        }
        if self.action in approver_actions:
            return [IsAuthenticated(), IsClaimApprover()]
        return [IsAuthenticated(), IsCompanyMember()]

    def get_serializer_class(self):
        if self.action == "list":
            return ClaimListSerializer
        if self.action == "retrieve":
            return ClaimDetailSerializer
        if self.action == "create":
            return ClaimCreateSerializer
        if self.action in ("partial_update", "update"):
            return ClaimUpdateSerializer
        if self.action == "approve":
            return ClaimApproveSerializer
        if self.action == "reject":
            return ClaimRejectSerializer
        if self.action == "cancel":
            return ClaimCancelSerializer
        if self.action == "assign_pay_period":
            return ClaimAssignPayPeriodSerializer
        return ClaimListSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        role = getattr(user, "role", None)
        # Approver roles see all company claims
        approver_roles = {"company_admin", "hr", "payroll_admin", "finance"}
        if role and role.code in approver_roles:
            return qs
        if getattr(user, "is_company_admin", False):
            return qs
        # Employees see only own claims
        try:
            emp = Employee.objects.get(
                company=user.company, user=user,
            )
            return qs.filter(employee=emp)
        except Employee.DoesNotExist:
            return qs.none()

    def perform_create(self, serializer):
        user = self.request.user
        company = user.company
        # Resolve employee for the current user
        try:
            employee = Employee.objects.get(company=company, user=user)
        except Employee.DoesNotExist:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied(
                "You must be linked as an employee to create claims."
            )
        data = serializer.validated_data
        instance = create_claim_draft(
            company=company, employee=employee, data=data,
            actor=user, request=self.request,
        )
        serializer.instance = instance

    def perform_update(self, serializer):
        instance = update_claim_draft(
            instance=serializer.instance,
            data=serializer.validated_data,
            actor=self.request.user,
            request=self.request,
        )
        serializer.instance = instance

    # ----- lifecycle actions -----------------------------------------------

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        claim = self.get_object()
        try:
            submit_claim(
                instance=claim,
                actor=request.user,
                request=request,
            )
        except (ClaimTransitionError, Exception) as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        claim = self.get_object()
        ser = ClaimCancelSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            cancel_claim(
                instance=claim,
                actor=request.user,
                request=request,
                notes=ser.validated_data.get("notes", ""),
            )
        except ClaimTransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        claim = self.get_object()
        ser = ClaimApproveSerializer(
            data=request.data, context={"request": request},
        )
        ser.is_valid(raise_exception=True)
        try:
            approve_claim(
                instance=claim,
                approved_amount=ser.validated_data["approved_amount"],
                actor=request.user,
                request=request,
                notes=ser.validated_data.get("notes", ""),
                pay_period=ser.validated_data.get("pay_period"),
            )
        except (ClaimTransitionError, PayPeriodNotOpenError, Exception) as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        claim = self.get_object()
        ser = ClaimRejectSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            reject_claim(
                instance=claim,
                reason=ser.validated_data["reason"],
                actor=request.user,
                request=request,
            )
        except ClaimTransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="assign-pay-period")
    def assign_pay_period(self, request, pk=None):
        claim = self.get_object()
        ser = ClaimAssignPayPeriodSerializer(
            data=request.data, context={"request": request},
        )
        ser.is_valid(raise_exception=True)
        try:
            assign_pay_period(
                instance=claim,
                pay_period=ser.validated_data["pay_period"],
                actor=request.user,
                request=request,
            )
        except (ClaimTransitionError, PayPeriodNotOpenError) as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="map-to-payroll")
    def map_to_payroll(self, request, pk=None):
        claim = self.get_object()
        try:
            map_claim_to_variable_input(
                instance=claim,
                actor=request.user,
                request=request,
            )
        except (
            ClaimTransitionError, PayPeriodNotOpenError, Exception,
        ) as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="mark-paid")
    def mark_paid(self, request, pk=None):
        claim = self.get_object()
        try:
            mark_claim_paid(
                instance=claim,
                actor=request.user,
                request=request,
            )
        except ClaimTransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimDetailSerializer(claim).data,
            status=status.HTTP_200_OK,
        )

    # ----- attachment sub-actions ------------------------------------------

    @action(detail=True, methods=["get", "post"], url_path="attachments")
    def attachments(self, request, pk=None):
        claim = self.get_object()
        if request.method == "GET":
            atts = ClaimAttachment.objects.filter(claim=claim)
            return Response(
                ClaimAttachmentSerializer(atts, many=True).data,
            )
        # POST: upload
        ser = ClaimAttachmentUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            attachment = upload_claim_attachment(
                claim=claim,
                file=ser.validated_data["file"],
                actor=request.user,
                request=request,
                notes=ser.validated_data.get("notes", ""),
            )
        except (ClaimTransitionError, Exception) as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            ClaimAttachmentSerializer(attachment).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True, methods=["delete"],
        url_path=r"attachments/(?P<attachment_id>[^/.]+)",
        url_name="attachment-delete",
    )
    def attachment_delete(self, request, pk=None, attachment_id=None):
        claim = self.get_object()
        try:
            attachment = ClaimAttachment.objects.get(
                pk=attachment_id, claim=claim,
            )
        except ClaimAttachment.DoesNotExist:
            return Response(
                {"detail": "Attachment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            delete_claim_attachment(
                attachment=attachment,
                actor=request.user,
                request=request,
            )
        except ClaimTransitionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
