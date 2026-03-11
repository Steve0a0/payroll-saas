"""
Serializers for the employees app.
"""
from rest_framework import serializers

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
from .validators import validate_aadhaar, validate_employee_id, validate_ifsc, validate_pan, validate_uan


# ---------------------------------------------------------------------------
# Department
# ---------------------------------------------------------------------------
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


class DepartmentSerializer(CompanyCodeUniqueMixin, serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = [
            "id", "company", "name", "code", "parent", "head",
            "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


class DepartmentListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for dropdowns / lists."""
    employee_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Department
        fields = ["id", "name", "code", "is_active", "employee_count"]


# ---------------------------------------------------------------------------
# Designation
# ---------------------------------------------------------------------------
class DesignationSerializer(CompanyCodeUniqueMixin, serializers.ModelSerializer):
    class Meta:
        model = Designation
        fields = [
            "id", "company", "name", "code", "level",
            "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


# ---------------------------------------------------------------------------
# Grade
# ---------------------------------------------------------------------------
class GradeSerializer(CompanyCodeUniqueMixin, serializers.ModelSerializer):
    class Meta:
        model = Grade
        fields = [
            "id", "company", "name", "code", "rank",
            "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


# ---------------------------------------------------------------------------
# Location
# ---------------------------------------------------------------------------
class LocationSerializer(CompanyCodeUniqueMixin, serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = [
            "id", "company", "name", "code",
            "address_line1", "address_line2", "city", "state",
            "country", "postal_code", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


# ---------------------------------------------------------------------------
# Employee Bank Detail
# ---------------------------------------------------------------------------
class EmployeeBankDetailSerializer(serializers.ModelSerializer):
    masked_account_number = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeBankDetail
        fields = [
            "id", "employee", "bank_name", "branch_name",
            "account_number", "masked_account_number", "ifsc_code", "swift_code",
            "account_type", "is_primary",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "employee", "masked_account_number", "created_at", "updated_at"]
        extra_kwargs = {"account_number": {"write_only": True}}

    def get_masked_account_number(self, obj):
        num = obj.account_number or ""
        if len(num) > 4:
            return "X" * (len(num) - 4) + num[-4:]
        return num

    def validate_ifsc_code(self, value):
        if value:
            validate_ifsc(value)
        return value


# ---------------------------------------------------------------------------
# Employee Statutory Detail
# ---------------------------------------------------------------------------
class EmployeeStatutoryDetailSerializer(serializers.ModelSerializer):
    masked_pan = serializers.SerializerMethodField()
    masked_aadhaar = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeStatutoryDetail
        fields = [
            "id", "employee",
            "pan", "masked_pan",
            "aadhaar", "masked_aadhaar",
            "uan", "pf_number", "esic_number",
            "tax_id", "social_security_number",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "employee", "masked_pan", "masked_aadhaar", "created_at", "updated_at"]
        extra_kwargs = {
            "pan": {"write_only": True},
            "aadhaar": {"write_only": True},
        }

    def get_masked_pan(self, obj):
        """Show only last 4 chars of PAN."""
        pan = obj.pan or ""
        if len(pan) > 4:
            return "XXXXXX" + pan[-4:]
        return pan

    def get_masked_aadhaar(self, obj):
        """Show only last 4 digits of Aadhaar."""
        aadhaar = obj.aadhaar or ""
        if len(aadhaar) > 4:
            return "XXXX-XXXX-" + aadhaar[-4:]
        return aadhaar

    def validate_pan(self, value):
        if value:
            validate_pan(value)
        return value

    def validate_aadhaar(self, value):
        if value:
            validate_aadhaar(value)
        return value

    def validate_uan(self, value):
        if value:
            validate_uan(value)
        return value


# ---------------------------------------------------------------------------
# Employee Document
# ---------------------------------------------------------------------------
class EmployeeDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeDocument
        fields = [
            "id", "employee", "title", "doc_type", "file",
            "description", "uploaded_by", "created_at",
        ]
        read_only_fields = ["id", "employee", "uploaded_by", "created_at"]


# ---------------------------------------------------------------------------
# Employee (nested write)
# ---------------------------------------------------------------------------
class EmployeeSerializer(serializers.ModelSerializer):
    """Full employee serializer for create/update."""
    statutory_detail = EmployeeStatutoryDetailSerializer(required=False, allow_null=True)
    bank_details = EmployeeBankDetailSerializer(many=True, required=False)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id", "company", "user", "employee_id",
            # Personal
            "first_name", "middle_name", "last_name",
            "date_of_birth", "gender", "marital_status", "blood_group",
            # Contact
            "personal_email", "work_email", "phone",
            "emergency_contact_name", "emergency_contact_phone",
            # Address
            "address_line1", "address_line2", "city", "state",
            "country", "postal_code",
            # Employment
            "department", "designation", "grade", "location",
            "reporting_manager", "employment_type",
            "date_of_joining", "date_of_confirmation", "date_of_exit",
            "notice_period_days", "status",
            # Meta
            "notes", "full_name",
            # Nested
            "statutory_detail", "bank_details",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "full_name", "created_at", "updated_at"]

    def validate_employee_id(self, value):
        validate_employee_id(value)
        # Check uniqueness within the company
        request = self.context.get("request")
        if request:
            from apps.companies.utils import get_request_company
            company = get_request_company(request)
            if company:
                qs = Employee.objects.filter(company=company, employee_id=value)
                # On update, exclude the current instance
                if self.instance:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    raise serializers.ValidationError(
                        "An employee with this Employee ID already exists."
                    )
        return value

    def create(self, validated_data):
        statutory_data = validated_data.pop("statutory_detail", None)
        bank_data_list = validated_data.pop("bank_details", [])

        employee = Employee.objects.create(**validated_data)

        if statutory_data:
            EmployeeStatutoryDetail.objects.create(employee=employee, **statutory_data)

        for bank_data in bank_data_list:
            EmployeeBankDetail.objects.create(employee=employee, **bank_data)

        return employee

    def update(self, instance, validated_data):
        statutory_data = validated_data.pop("statutory_detail", None)
        bank_data_list = validated_data.pop("bank_details", None)

        # Update employee fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update / create statutory detail
        if statutory_data is not None:
            stat_obj, _ = EmployeeStatutoryDetail.objects.get_or_create(employee=instance)
            for attr, value in statutory_data.items():
                setattr(stat_obj, attr, value)
            stat_obj.save()

        # Replace bank details if provided
        if bank_data_list is not None:
            instance.bank_details.all().delete()
            for bank_data in bank_data_list:
                EmployeeBankDetail.objects.create(employee=instance, **bank_data)

        return instance


class EmployeeListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    full_name = serializers.CharField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    designation_name = serializers.CharField(source="designation.name", read_only=True, default="")
    location_name = serializers.CharField(source="location.name", read_only=True, default="")

    class Meta:
        model = Employee
        fields = [
            "id", "employee_id", "first_name", "last_name", "full_name",
            "work_email", "department", "department_name",
            "designation", "designation_name",
            "location", "location_name",
            "employment_type", "status", "date_of_joining",
        ]
