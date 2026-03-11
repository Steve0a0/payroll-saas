"""
URL configuration for the payroll app.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PayPeriodViewSet, PayrollCalendarViewSet

router = DefaultRouter()
router.register("calendars", PayrollCalendarViewSet, basename="payrollcalendar")
router.register("periods", PayPeriodViewSet, basename="payperiod")

urlpatterns = [
    path("", include(router.urls)),
]
