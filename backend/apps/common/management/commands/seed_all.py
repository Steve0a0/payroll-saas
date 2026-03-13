"""
Management command: seed_all

Runs ALL seed commands in the correct order to fully populate a fresh
database with demo data.  Idempotent — safe to run multiple times.

Usage:
    python manage.py seed_all
    python manage.py seed_all --company-subdomain northwind
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Seed roles, demo company, admin user, employees, "
        "salary components, compensation, and payroll calendar."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--company-name",
            type=str,
            default="Northwind Technologies Pvt. Ltd.",
            help="Company name (default: Northwind Technologies Pvt. Ltd.)",
        )
        parser.add_argument(
            "--company-subdomain",
            type=str,
            default="northwind",
            help="Company subdomain (default: northwind)",
        )
        parser.add_argument(
            "--admin-email",
            type=str,
            default="admin@demo.com",
            help="Admin user email (default: admin@demo.com)",
        )
        parser.add_argument(
            "--admin-password",
            type=str,
            default="admin123!",
            help="Admin user password (default: admin123!)",
        )

    def handle(self, *args, **options):
        name = options["company_name"]
        subdomain = options["company_subdomain"]
        email = options["admin_email"]
        password = options["admin_password"]

        self.stdout.write(self.style.MIGRATE_HEADING(
            "\n=== Seeding all demo data ===\n"
        ))

        # 1. Roles & permissions
        self.stdout.write("1/7  Seeding roles & permissions...")
        call_command("seed_roles", verbosity=0)
        self.stdout.write(self.style.SUCCESS("     Done."))

        # 2. Demo company
        self.stdout.write("2/7  Creating demo company...")
        call_command(
            "create_demo_company",
            name=name,
            subdomain=subdomain,
            verbosity=1,
        )

        # 3. Platform super-admin (scope=platform, no company link)
        self.stdout.write("3/8  Creating platform super-admin...")
        call_command(
            "create_demo_user",
            email=email,
            password=password,
            scope="platform",
            role="platform_super_admin",
            superuser=True,
            verbosity=1,
        )

        # 4. Company admin user (scope=company, linked to demo company)
        company_email = f"companyadmin@{subdomain}.com"
        self.stdout.write("4/8  Creating company admin user...")
        call_command(
            "create_demo_user",
            email=company_email,
            password=password,
            scope="company",
            role="company_admin",
            company_subdomain=subdomain,
            verbosity=1,
        )

        # 5. Sample employees
        self.stdout.write("5/8  Seeding sample employees...")
        call_command(
            "seed_sample_employees",
            company_subdomain=subdomain,
            verbosity=1,
        )

        # 6. Salary components
        self.stdout.write("6/8  Seeding salary components...")
        call_command(
            "seed_salary_components",
            company_subdomain=subdomain,
            verbosity=1,
        )

        # 7. Compensation structures & assignments
        self.stdout.write("7/9  Seeding compensation data...")
        call_command(
            "seed_demo_compensation",
            company_subdomain=subdomain,
            verbosity=1,
        )

        # 8. Payroll calendar & periods
        self.stdout.write("8/9  Seeding payroll calendar...")
        call_command(
            "seed_demo_payroll_calendar",
            company_subdomain=subdomain,
            verbosity=1,
        )

        # 9. Claims & Reimbursements
        self.stdout.write("9/9  Seeding claim types & sample claims...")
        call_command("seed_claims", verbosity=1)

        company_email = f"companyadmin@{subdomain}.com"
        self.stdout.write(self.style.SUCCESS(
            "\n=== All demo data seeded successfully! ===\n"
            f"    Platform admin : {email} / {password}\n"
            f"    Company admin  : {company_email} / {password}\n"
            f"    Company: {name} ({subdomain})\n"
        ))
