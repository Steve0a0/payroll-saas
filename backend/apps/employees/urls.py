"""
URL routes for the employees app.
All routes are under /api/v1/employees/...
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"departments", views.DepartmentViewSet, basename="department")
router.register(r"designations", views.DesignationViewSet, basename="designation")
router.register(r"grades", views.GradeViewSet, basename="grade")
router.register(r"locations", views.LocationViewSet, basename="location")
router.register(r"employees", views.EmployeeViewSet, basename="employee")

# Nested routes under /employees/<employee_pk>/
bank_detail_list = views.EmployeeBankDetailViewSet.as_view({"get": "list", "post": "create"})
bank_detail_detail = views.EmployeeBankDetailViewSet.as_view({
    "get": "retrieve", "put": "update",
    "patch": "partial_update", "delete": "destroy",
})

document_list = views.EmployeeDocumentViewSet.as_view({"get": "list", "post": "create"})
document_detail = views.EmployeeDocumentViewSet.as_view({
    "get": "retrieve", "put": "update",
    "patch": "partial_update", "delete": "destroy",
})

nested_urlpatterns = [
    path("<uuid:employee_pk>/bank-details/", bank_detail_list, name="employee-bank-list"),
    path("<uuid:employee_pk>/bank-details/<uuid:pk>/", bank_detail_detail, name="employee-bank-detail"),
    path("<uuid:employee_pk>/statutory/", views.EmployeeStatutoryDetailView.as_view(), name="employee-statutory"),
    path("<uuid:employee_pk>/documents/", document_list, name="employee-document-list"),
    path("<uuid:employee_pk>/documents/<uuid:pk>/", document_detail, name="employee-document-detail"),
]

urlpatterns = router.urls + [
    path("employees/", include(nested_urlpatterns)),
]
