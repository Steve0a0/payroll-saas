"""
URL routes for the compensation app.
"""
from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"components", views.SalaryComponentViewSet, basename="salary-component")
router.register(r"structures", views.SalaryStructureViewSet, basename="salary-structure")

# Nested employee salary assignment routes
assignment_list = views.EmployeeSalaryAssignmentViewSet.as_view({"get": "list", "post": "create"})
assignment_detail = views.EmployeeSalaryAssignmentViewSet.as_view({"get": "retrieve"})
assignment_current = views.EmployeeSalaryAssignmentViewSet.as_view({"get": "current"})
assignment_close = views.EmployeeSalaryAssignmentViewSet.as_view({"post": "close"})

employee_assignment_urlpatterns = [
    path(
        "<uuid:employee_pk>/salary-assignments/",
        assignment_list,
        name="employee-salary-assignment-list",
    ),
    path(
        "<uuid:employee_pk>/salary-assignments/current/",
        assignment_current,
        name="employee-salary-assignment-current",
    ),
    path(
        "<uuid:employee_pk>/salary-assignments/<uuid:pk>/",
        assignment_detail,
        name="employee-salary-assignment-detail",
    ),
    path(
        "<uuid:employee_pk>/salary-assignments/<uuid:pk>/close/",
        assignment_close,
        name="employee-salary-assignment-close",
    ),
]

urlpatterns = router.urls + [
    path("preview/", views.SalaryPreviewView.as_view(), name="salary-preview"),
]
