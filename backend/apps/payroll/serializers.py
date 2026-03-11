"""
Serializers for Payroll Calendar & Pay Periods.
"""
from rest_framework import serializers

from apps.companies.models import Company

from .models import PayPeriod, PayPeriodStatus, PayrollCalendar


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
