"""
Filters for Employee querysets — used by DRF views.
"""
from django_filters import rest_framework as filters

from .models import Employee


class EmployeeFilter(filters.FilterSet):
    status = filters.CharFilter(field_name="status")
    department = filters.UUIDFilter(field_name="department_id")
    designation = filters.UUIDFilter(field_name="designation_id")
    grade = filters.UUIDFilter(field_name="grade_id")
    location = filters.UUIDFilter(field_name="location_id")
    employment_type = filters.CharFilter(field_name="employment_type")
    search = filters.CharFilter(method="filter_search")
    joined_after = filters.DateFilter(field_name="date_of_joining", lookup_expr="gte")
    joined_before = filters.DateFilter(field_name="date_of_joining", lookup_expr="lte")

    class Meta:
        model = Employee
        fields = [
            "status", "department", "designation", "grade",
            "location", "employment_type",
        ]

    def filter_search(self, queryset, name, value):
        from django.db.models import Q
        return queryset.filter(
            Q(first_name__icontains=value)
            | Q(last_name__icontains=value)
            | Q(employee_id__icontains=value)
            | Q(work_email__icontains=value)
        )
