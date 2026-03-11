from django.contrib import admin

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


# ---------------------------------------------------------------------------
# Inlines
# ---------------------------------------------------------------------------
class BankDetailInline(admin.TabularInline):
    model = EmployeeBankDetail
    extra = 0


class StatutoryDetailInline(admin.StackedInline):
    model = EmployeeStatutoryDetail
    extra = 0
    max_num = 1


class DocumentInline(admin.TabularInline):
    model = EmployeeDocument
    extra = 0
    readonly_fields = ("uploaded_by",)


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "parent", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "code")


@admin.register(Designation)
class DesignationAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "level", "company", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "code")


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "rank", "company", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "code")


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "city", "state", "country", "company", "is_active")
    list_filter = ("company", "is_active", "country")
    search_fields = ("name", "code", "city")


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee_id",
        "first_name",
        "last_name",
        "department",
        "designation",
        "status",
        "date_of_joining",
        "company",
    )
    list_filter = ("company", "status", "employment_type", "department")
    search_fields = ("employee_id", "first_name", "last_name", "work_email")
    inlines = [StatutoryDetailInline, BankDetailInline, DocumentInline]
    raw_id_fields = ("company", "user", "department", "designation", "grade", "location", "reporting_manager")


@admin.register(EmployeeBankDetail)
class EmployeeBankDetailAdmin(admin.ModelAdmin):
    list_display = ("employee", "bank_name", "account_type", "is_primary")
    list_filter = ("is_primary", "account_type")


@admin.register(EmployeeStatutoryDetail)
class EmployeeStatutoryDetailAdmin(admin.ModelAdmin):
    list_display = ("employee", "masked_pan", "masked_aadhaar", "uan")

    @admin.display(description="PAN")
    def masked_pan(self, obj):
        pan = obj.pan or ""
        return f"XXXXXX{pan[-4:]}" if len(pan) > 4 else pan

    @admin.display(description="Aadhaar")
    def masked_aadhaar(self, obj):
        aadhaar = obj.aadhaar or ""
        return f"XXXX-XXXX-{aadhaar[-4:]}" if len(aadhaar) > 4 else aadhaar


@admin.register(EmployeeDocument)
class EmployeeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "doc_type", "employee", "uploaded_by", "created_at")
    list_filter = ("doc_type",)
