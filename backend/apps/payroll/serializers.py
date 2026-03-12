"""
Serializers for Payroll Calendar, Pay Periods,
Attendance / Variable Inputs, and Upload Batches.
"""
from rest_framework import serializers

from apps.companies.models import Company

from .models import (
    AttendanceInput,
    PayPeriod,
    PayrollCalendar,
    UploadBatch,
    UploadRowError,
    UploadType,
    VariableInput,
)
from .validators import validate_upload_file


# ====================================================================
#  PayrollCalendar
# ====================================================================


class PayrollCalendarSerializer(serializers.ModelSerializer):
    """Read serializer — full representation."""

    period_count = serializers.SerializerMethodField()

    class Meta:
        model = PayrollCalendar
        fields = [
            "id",
            "name",
            "code",
            "description",
            "country_code",
            "timezone",
            "period_type",
            "pay_day",
            "cutoff_day",
            "is_active",
            "is_default",
            "created_by",
            "period_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]

    def get_period_count(self, obj) -> int:
        return obj.periods.count()


class PayrollCalendarWriteSerializer(serializers.ModelSerializer):
    """Write serializer — create / update calendars."""

    class Meta:
        model = PayrollCalendar
        fields = [
            "name",
            "code",
            "description",
            "country_code",
            "timezone",
            "period_type",
            "pay_day",
            "cutoff_day",
            "is_active",
            "is_default",
        ]

    def validate_code(self, value: str) -> str:
        value = value.strip().upper()
        qs = PayrollCalendar.objects.filter(
            company=self._get_company(),
            code=value,
        )
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                f"A calendar with code '{value}' already exists."
            )
        return value

    def validate_pay_day(self, value: int) -> int:
        if not 1 <= value <= 28:
            raise serializers.ValidationError("Pay day must be between 1 and 28.")
        return value

    def validate_cutoff_day(self, value: int) -> int:
        if not 1 <= value <= 28:
            raise serializers.ValidationError("Cutoff day must be between 1 and 28.")
        return value

    def _get_company(self) -> Company:
        return self.context["request"].user.company


# ====================================================================
#  PayPeriod
# ====================================================================


class PayPeriodSerializer(serializers.ModelSerializer):
    """Read serializer — full period representation."""

    calendar_code = serializers.CharField(source="calendar.code", read_only=True)
    calendar_name = serializers.CharField(source="calendar.name", read_only=True)
    locked_by_email = serializers.EmailField(
        source="locked_by.email", read_only=True, default=None,
    )
    closed_by_email = serializers.EmailField(
        source="closed_by.email", read_only=True, default=None,
    )
    is_editable = serializers.BooleanField(read_only=True)

    class Meta:
        model = PayPeriod
        fields = [
            "id",
            "calendar",
            "calendar_code",
            "calendar_name",
            "financial_year_label",
            "fy_start_year",
            "month",
            "period_start",
            "period_end",
            "calendar_days",
            "working_days",
            "status",
            "is_editable",
            "locked_at",
            "locked_by",
            "locked_by_email",
            "closed_at",
            "closed_by",
            "closed_by_email",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PayPeriodListSerializer(serializers.ModelSerializer):
    """Compact list serializer."""

    calendar_code = serializers.CharField(source="calendar.code", read_only=True)
    is_editable = serializers.BooleanField(read_only=True)

    class Meta:
        model = PayPeriod
        fields = [
            "id",
            "calendar",
            "calendar_code",
            "financial_year_label",
            "fy_start_year",
            "month",
            "period_start",
            "period_end",
            "calendar_days",
            "working_days",
            "status",
            "is_editable",
        ]
        read_only_fields = fields


# ====================================================================
#  Action serializers (input)
# ====================================================================


class GeneratePeriodsSerializer(serializers.Serializer):
    """Input for generating FY periods."""

    fy_start_year = serializers.IntegerField(
        min_value=2020,
        max_value=2099,
        help_text="Start year of the FY (e.g. 2025 for FY 2025-2026 in India).",
    )


class PeriodActionSerializer(serializers.Serializer):
    """Input for lock / unlock / close actions."""

    notes = serializers.CharField(required=False, allow_blank=True, default="")


# ====================================================================
#  Attendance Input
# ====================================================================


class AttendanceInputSerializer(serializers.ModelSerializer):
    """Read serializer — full representation."""

    employee_name = serializers.SerializerMethodField()
    employee_code = serializers.CharField(
        source="employee.employee_id", read_only=True,
    )

    class Meta:
        model = AttendanceInput
        fields = [
            "id",
            "pay_period",
            "employee",
            "employee_code",
            "employee_name",
            "paid_days",
            "lop_days",
            "overtime_hours",
            "shift_allowance_amount",
            "source",
            "uploaded_batch",
            "remarks",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, obj) -> str:
        emp = obj.employee
        return f"{emp.first_name} {emp.last_name}".strip()


class AttendanceInputWriteSerializer(serializers.ModelSerializer):
    """Create / update single attendance input."""

    class Meta:
        model = AttendanceInput
        fields = [
            "pay_period",
            "employee",
            "paid_days",
            "lop_days",
            "overtime_hours",
            "shift_allowance_amount",
            "remarks",
        ]

    def validate(self, attrs):
        pay_period = attrs.get("pay_period") or (
            self.instance.pay_period if self.instance else None
        )
        if pay_period and not pay_period.is_editable:
            raise serializers.ValidationError(
                "This pay period is not open for edits."
            )
        paid = attrs.get(
            "paid_days",
            self.instance.paid_days if self.instance else 0,
        )
        lop = attrs.get(
            "lop_days",
            self.instance.lop_days if self.instance else 0,
        )
        if pay_period and (paid + lop) > pay_period.calendar_days:
            raise serializers.ValidationError(
                "paid_days + lop_days cannot exceed calendar days "
                f"({pay_period.calendar_days})."
            )
        return attrs


class AttendanceInputListSerializer(serializers.ModelSerializer):
    """Compact list serializer."""

    employee_code = serializers.CharField(
        source="employee.employee_id", read_only=True,
    )

    class Meta:
        model = AttendanceInput
        fields = [
            "id",
            "pay_period",
            "employee",
            "employee_code",
            "paid_days",
            "lop_days",
            "overtime_hours",
            "shift_allowance_amount",
            "source",
        ]
        read_only_fields = fields


class BulkAttendanceInputSerializer(serializers.Serializer):
    """Container for bulk upsert of attendance rows."""

    pay_period = serializers.PrimaryKeyRelatedField(
        queryset=PayPeriod.objects.all()
    )
    rows = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
        max_length=500,
    )


# ====================================================================
#  Variable Input
# ====================================================================


class VariableInputSerializer(serializers.ModelSerializer):
    """Read serializer — full representation."""

    employee_name = serializers.SerializerMethodField()
    employee_code = serializers.CharField(
        source="employee.employee_id", read_only=True,
    )
    component_code = serializers.CharField(
        source="component.code", read_only=True,
    )
    component_name = serializers.CharField(
        source="component.name", read_only=True,
    )

    class Meta:
        model = VariableInput
        fields = [
            "id",
            "pay_period",
            "employee",
            "employee_code",
            "employee_name",
            "component",
            "component_code",
            "component_name",
            "amount",
            "input_type",
            "description",
            "source",
            "uploaded_batch",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, obj) -> str:
        emp = obj.employee
        return f"{emp.first_name} {emp.last_name}".strip()


class VariableInputWriteSerializer(serializers.ModelSerializer):
    """Create / update single variable input."""

    class Meta:
        model = VariableInput
        fields = [
            "pay_period",
            "employee",
            "component",
            "amount",
            "input_type",
            "description",
        ]

    def validate(self, attrs):
        pay_period = attrs.get("pay_period") or (
            self.instance.pay_period if self.instance else None
        )
        if pay_period and not pay_period.is_editable:
            raise serializers.ValidationError(
                "This pay period is not open for edits."
            )
        amount = attrs.get(
            "amount",
            self.instance.amount if self.instance else 0,
        )
        if amount < 0:
            raise serializers.ValidationError(
                {"amount": "Amount must be >= 0."}
            )
        return attrs


class VariableInputListSerializer(serializers.ModelSerializer):
    """Compact list serializer."""

    employee_code = serializers.CharField(
        source="employee.employee_id", read_only=True,
    )
    component_code = serializers.CharField(
        source="component.code", read_only=True,
    )

    class Meta:
        model = VariableInput
        fields = [
            "id",
            "pay_period",
            "employee",
            "employee_code",
            "component",
            "component_code",
            "amount",
            "input_type",
            "source",
        ]
        read_only_fields = fields


class BulkVariableInputSerializer(serializers.Serializer):
    """Container for bulk upsert of variable-input rows."""

    pay_period = serializers.PrimaryKeyRelatedField(
        queryset=PayPeriod.objects.all()
    )
    rows = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
        max_length=500,
    )


# ====================================================================
#  Upload Batch
# ====================================================================


class UploadBatchSerializer(serializers.ModelSerializer):
    """Read serializer — full batch representation."""

    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, default=None,
    )
    error_count = serializers.SerializerMethodField()

    class Meta:
        model = UploadBatch
        fields = [
            "id",
            "pay_period",
            "upload_type",
            "source",
            "status",
            "total_rows",
            "success_rows",
            "failed_rows",
            "error_count",
            "notes",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_error_count(self, obj) -> int:
        return obj.row_errors.count()


class UploadBatchListSerializer(serializers.ModelSerializer):
    """Compact list serializer for batch listing."""

    class Meta:
        model = UploadBatch
        fields = [
            "id",
            "pay_period",
            "upload_type",
            "status",
            "total_rows",
            "success_rows",
            "failed_rows",
            "created_at",
        ]
        read_only_fields = fields


class UploadBatchCreateSerializer(serializers.Serializer):
    """Input for initiating a CSV upload."""

    pay_period = serializers.PrimaryKeyRelatedField(
        queryset=PayPeriod.objects.all()
    )
    upload_type = serializers.ChoiceField(
        choices=UploadType.choices,
    )
    file = serializers.FileField()

    def validate_pay_period(self, value):
        if not value.is_editable:
            raise serializers.ValidationError(
                "This pay period is not open for edits."
            )
        return value

    def validate_file(self, value):
        validate_upload_file(value)
        return value


class UploadRowErrorSerializer(serializers.ModelSerializer):
    """Row-level error details."""

    class Meta:
        model = UploadRowError
        fields = [
            "id",
            "batch",
            "row_number",
            "employee_code",
            "raw_row",
            "errors",
        ]
        read_only_fields = fields
