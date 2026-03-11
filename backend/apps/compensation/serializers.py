"""
Serializers for the compensation app.
"""
from decimal import Decimal

from rest_framework import serializers

from .models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)


class CompanyCodeUniqueMixin:
    """Validates that a `code` field is unique within the company."""

    def validate_code(self, value):
        request = self.context.get("request")
        if request:
            from apps.companies.utils import get_request_company
            company = get_request_company(request)
            if company:
                qs = self.Meta.model.objects.filter(company=company, code=value)
                if self.instance:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    raise serializers.ValidationError(
                        f"A {self.Meta.model._meta.verbose_name} with this code already exists."
                    )
        return value


# ---------------------------------------------------------------------------
# Salary Component
# ---------------------------------------------------------------------------
class SalaryComponentSerializer(CompanyCodeUniqueMixin, serializers.ModelSerializer):
    class Meta:
        model = SalaryComponent
        fields = [
            "id", "company", "name", "code",
            "component_type", "category",
            "taxability", "is_statutory", "show_on_payslip",
            "is_proratable", "is_pf_wage", "is_esic_wage",
            "is_pt_wage", "is_gross_component",
            "statutory_rate", "is_active", "description",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


class SalaryComponentListSerializer(serializers.ModelSerializer):
    """Lightweight for dropdowns."""

    class Meta:
        model = SalaryComponent
        fields = ["id", "name", "code", "component_type", "category", "taxability", "is_active"]


# ---------------------------------------------------------------------------
# Salary Structure Line
# ---------------------------------------------------------------------------
class SalaryStructureLineSerializer(serializers.ModelSerializer):
    component_name = serializers.CharField(source="component.name", read_only=True)
    component_code = serializers.CharField(source="component.code", read_only=True)
    component_type = serializers.CharField(source="component.component_type", read_only=True)

    class Meta:
        model = SalaryStructureLine
        fields = [
            "id", "structure", "component",
            "component_name", "component_code", "component_type",
            "calc_type", "value", "formula", "sort_order",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "structure", "created_at", "updated_at"]


class SalaryStructureLineWriteSerializer(serializers.ModelSerializer):
    """For creating/updating lines within the structure."""

    class Meta:
        model = SalaryStructureLine
        fields = ["component", "calc_type", "value", "formula", "sort_order"]


# ---------------------------------------------------------------------------
# Salary Structure
# ---------------------------------------------------------------------------
class SalaryStructureSerializer(serializers.ModelSerializer):
    lines = SalaryStructureLineSerializer(many=True, read_only=True)

    class Meta:
        model = SalaryStructure
        fields = [
            "id", "company", "name", "code", "description",
            "is_active", "created_by", "lines",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_by", "created_at", "updated_at"]


class SalaryStructureWriteSerializer(CompanyCodeUniqueMixin, serializers.ModelSerializer):
    """Create/update structure with inline lines."""
    lines = SalaryStructureLineWriteSerializer(many=True, required=False)

    class Meta:
        model = SalaryStructure
        fields = [
            "id", "name", "code", "description", "is_active", "lines",
        ]
        read_only_fields = ["id"]

    def validate_lines(self, value):
        """Run structure line validation rules."""
        from django.core.exceptions import ValidationError as DjangoValidationError
        from .validators import validate_structure_lines

        # Convert ordered-dict line data for validation
        lines_data = []
        for line in value:
            lines_data.append({
                "component": line["component"],
                "calc_type": line.get("calc_type", "pct_ctc"),
                "value": line.get("value", 0),
                "formula": line.get("formula", ""),
            })
        try:
            validate_structure_lines(lines_data)
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.message)
        return value

    def create(self, validated_data):
        from django.db import transaction

        lines_data = validated_data.pop("lines", [])
        with transaction.atomic():
            structure = SalaryStructure.objects.create(**validated_data)
            for line_data in lines_data:
                SalaryStructureLine.objects.create(structure=structure, **line_data)
        return structure

    def update(self, instance, validated_data):
        from django.db import transaction

        lines_data = validated_data.pop("lines", None)

        with transaction.atomic():
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()

            if lines_data is not None:
                instance.lines.all().delete()
                for line_data in lines_data:
                    SalaryStructureLine.objects.create(structure=instance, **line_data)

        return instance


class SalaryStructureListSerializer(serializers.ModelSerializer):
    line_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = SalaryStructure
        fields = ["id", "name", "code", "is_active", "line_count", "created_at"]


# ---------------------------------------------------------------------------
# Employee Salary Assignment
# ---------------------------------------------------------------------------
class EmployeeSalaryAssignmentSerializer(serializers.ModelSerializer):
    structure_name = serializers.CharField(source="structure.name", read_only=True)
    structure_code = serializers.CharField(source="structure.code", read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.full_name", read_only=True, default="")

    class Meta:
        model = EmployeeSalaryAssignment
        fields = [
            "id", "employee", "structure",
            "structure_name", "structure_code",
            "annual_ctc", "effective_from", "effective_to",
            "is_active", "reason",
            "approved_by", "approved_by_name",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "employee", "approved_by", "created_at", "updated_at"]


class EmployeeSalaryAssignmentWriteSerializer(serializers.Serializer):
    """For creating a new salary assignment via the API."""
    structure = serializers.UUIDField()
    annual_ctc = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0"))
    effective_from = serializers.DateField()
    effective_to = serializers.DateField(required=False, allow_null=True)
    reason = serializers.CharField(max_length=200, required=False, default="")


# ---------------------------------------------------------------------------
# Salary Preview (read-only)
# ---------------------------------------------------------------------------
class SalaryPreviewRequestSerializer(serializers.Serializer):
    """Input for the salary preview endpoint."""
    structure_id = serializers.UUIDField()
    annual_ctc = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0"))
