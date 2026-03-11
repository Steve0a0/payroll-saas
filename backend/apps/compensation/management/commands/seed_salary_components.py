"""
Management command: seed_salary_components

Creates a standard set of Indian payroll salary components for a company.
Usage:
    python manage.py seed_salary_components --company-subdomain mycompany
"""
from django.core.management.base import BaseCommand, CommandError

from apps.companies.models import Company
from apps.compensation.models import SalaryComponent


DEFAULT_COMPONENTS = [
    # Earnings
    {
        "name": "Basic Pay", "code": "BASIC", "component_type": "earning",
        "category": "basic", "taxability": "taxable", "is_statutory": False,
        "is_pf_wage": True, "is_esic_wage": True, "is_pt_wage": True,
    },
    {
        "name": "House Rent Allowance", "code": "HRA",
        "component_type": "earning", "category": "hra",
        "taxability": "partial", "is_statutory": False,
    },
    {
        "name": "Dearness Allowance", "code": "DA",
        "component_type": "earning", "category": "da",
        "taxability": "taxable", "is_statutory": False,
        "is_pf_wage": True, "is_esic_wage": True,
    },
    {
        "name": "Conveyance Allowance", "code": "CONV",
        "component_type": "earning", "category": "conveyance",
        "taxability": "exempt", "is_statutory": False,
    },
    {
        "name": "Medical Allowance", "code": "MED",
        "component_type": "earning", "category": "medical",
        "taxability": "exempt", "is_statutory": False,
    },
    {
        "name": "Special Allowance", "code": "SA",
        "component_type": "earning", "category": "special",
        "taxability": "taxable", "is_statutory": False,
    },
    {
        "name": "Leave Travel Allowance", "code": "LTA",
        "component_type": "earning", "category": "lta",
        "taxability": "partial", "is_statutory": False,
        "is_proratable": False,
    },
    {
        "name": "Bonus", "code": "BONUS", "component_type": "earning",
        "category": "bonus", "taxability": "taxable",
        "is_statutory": False, "is_proratable": False,
    },
    # Deductions
    {
        "name": "Employee Provident Fund", "code": "PF_EMP",
        "component_type": "deduction", "category": "pf",
        "taxability": "exempt", "is_statutory": True,
        "statutory_rate": "0.1200", "is_gross_component": False,
    },
    {
        "name": "Employee ESI", "code": "ESI_EMP",
        "component_type": "deduction", "category": "esic",
        "taxability": "exempt", "is_statutory": True,
        "statutory_rate": "0.0075", "is_gross_component": False,
    },
    {
        "name": "Professional Tax", "code": "PT",
        "component_type": "deduction", "category": "pt",
        "taxability": "exempt", "is_statutory": True,
        "is_gross_component": False,
    },
    {
        "name": "TDS / Income Tax", "code": "TDS",
        "component_type": "deduction", "category": "tds",
        "taxability": "exempt", "is_statutory": True,
        "is_gross_component": False,
    },
    # Employer contributions
    {
        "name": "Employer Provident Fund", "code": "PF_ER",
        "component_type": "employer_contribution", "category": "pf",
        "taxability": "exempt", "is_statutory": True,
        "statutory_rate": "0.1200", "is_gross_component": False,
    },
    {
        "name": "Employer ESI", "code": "ESI_ER",
        "component_type": "employer_contribution", "category": "esic",
        "taxability": "exempt", "is_statutory": True,
        "statutory_rate": "0.0325", "is_gross_component": False,
    },
]


class Command(BaseCommand):
    help = "Seed standard salary components for a company."

    def add_arguments(self, parser):
        parser.add_argument(
            "--company-subdomain",
            type=str,
            required=True,
            help="Subdomain of the company to seed components for.",
        )

    def handle(self, *args, **options):
        subdomain = options["company_subdomain"]
        try:
            company = Company.objects.get(subdomain=subdomain)
        except Company.DoesNotExist:
            raise CommandError(f"Company with subdomain '{subdomain}' not found.")

        created = 0
        skipped = 0
        for comp_data in DEFAULT_COMPONENTS:
            _, is_new = SalaryComponent.objects.get_or_create(
                company=company,
                code=comp_data["code"],
                defaults=comp_data,
            )
            if is_new:
                created += 1
            else:
                skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done: {created} components created, {skipped} already existed "
                f"for company '{company.name}'."
            )
        )
