"""
Management command: seed_demo_payroll_calendar

Creates a default monthly payroll calendar for a company and generates
FY 2025-2026 periods.

Usage:
    python manage.py seed_demo_payroll_calendar --company-subdomain avera
"""
from django.core.management.base import BaseCommand, CommandError

from apps.companies.models import Company
from apps.payroll.models import PayrollCalendar
from apps.payroll.services import generate_periods


class Command(BaseCommand):
    help = "Seed a demo payroll calendar with FY 2025-2026 periods."

    def add_arguments(self, parser):
        parser.add_argument(
            "--company-subdomain",
            type=str,
            required=True,
            help="Subdomain of the company to seed the calendar for.",
        )

    def handle(self, *args, **options):
        subdomain = options["company_subdomain"]
        try:
            company = Company.objects.get(subdomain=subdomain)
        except Company.DoesNotExist:
            raise CommandError(f"Company with subdomain '{subdomain}' not found.")

        # Create calendar
        cal, created = PayrollCalendar.objects.get_or_create(
            company=company,
            code="MON_IN",
            defaults={
                "name": "Monthly Payroll (India)",
                "description": "Standard monthly payroll calendar for India FY (Apr-Mar).",
                "country_code": "IN",
                "timezone": "Asia/Kolkata",
                "period_type": "monthly",
                "pay_day": 1,
                "cutoff_day": 25,
                "is_active": True,
                "is_default": True,
            },
        )
        if created:
            self.stdout.write(self.style.SUCCESS(
                f"  Created calendar: {cal.name} ({cal.code})"
            ))
        else:
            self.stdout.write(f"  Calendar already exists: {cal.name} ({cal.code})")

        # Generate FY 2025-2026 periods
        try:
            periods = generate_periods(cal, 2025)
            self.stdout.write(self.style.SUCCESS(
                f"  Generated {len(periods)} periods for FY 2025-2026"
            ))
        except ValueError as exc:
            self.stdout.write(f"  Periods already exist: {exc}")

        self.stdout.write(self.style.SUCCESS("Done."))
