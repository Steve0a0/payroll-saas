"""
Management command to create a demo company with default settings.
Usage: python manage.py create_demo_company
"""
from django.core.management.base import BaseCommand

from apps.companies.models import Company, CompanySettings


class Command(BaseCommand):
    help = "Create a demo company with default settings for development."

    def add_arguments(self, parser):
        parser.add_argument(
            "--name",
            type=str,
            default="Demo Company",
            help="Company name (default: Demo Company)",
        )
        parser.add_argument(
            "--subdomain",
            type=str,
            default="demo",
            help="Company subdomain (default: demo)",
        )

    def handle(self, *args, **options):
        name = options["name"]
        subdomain = options["subdomain"]

        company, created = Company.objects.get_or_create(
            subdomain=subdomain,
            defaults={
                "name": name,
                "legal_name": f"{name} Ltd.",
                "country_code": "US",
                "timezone": "America/New_York",
                "currency": "USD",
                "status": Company.Status.ACTIVE,
            },
        )

        if created:
            CompanySettings.objects.create(company=company)
            self.stdout.write(self.style.SUCCESS(
                f'Created company "{company.name}" (id={company.id}, subdomain={subdomain})'
            ))
        else:
            self.stdout.write(self.style.WARNING(
                f'Company with subdomain "{subdomain}" already exists (id={company.id})'
            ))
