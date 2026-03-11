from django.contrib import admin

from .models import (
    EmployeeSalaryAssignment,
    SalaryComponent,
    SalaryStructure,
    SalaryStructureLine,
)


class SalaryStructureLineInline(admin.TabularInline):
    model = SalaryStructureLine
    extra = 1
    raw_id_fields = ("component",)


@admin.register(SalaryComponent)
class SalaryComponentAdmin(admin.ModelAdmin):
    list_display = (
        "name", "code", "component_type", "category",
        "taxability", "is_statutory", "is_pf_wage", "is_esic_wage",
        "is_gross_component", "is_active", "company",
    )
    list_filter = (
        "company", "component_type", "category", "is_active",
        "is_statutory", "taxability", "is_pf_wage", "is_esic_wage",
    )
    search_fields = ("name", "code")


@admin.register(SalaryStructure)
class SalaryStructureAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "is_active", "created_by", "created_at")
    list_filter = ("company", "is_active")
    search_fields = ("name", "code")
    inlines = [SalaryStructureLineInline]
    raw_id_fields = ("company", "created_by")


@admin.register(SalaryStructureLine)
class SalaryStructureLineAdmin(admin.ModelAdmin):
    list_display = ("structure", "component", "calc_type", "value", "sort_order")
    list_filter = ("calc_type",)
    raw_id_fields = ("structure", "component")


@admin.register(EmployeeSalaryAssignment)
class EmployeeSalaryAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "employee", "structure", "annual_ctc",
        "effective_from", "effective_to", "is_active",
    )
    list_filter = ("is_active", "effective_from")
    raw_id_fields = ("employee", "structure", "approved_by")
