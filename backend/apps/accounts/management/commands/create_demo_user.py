"""
Management command to create a demo user.
Usage: python manage.py create_demo_user
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.access.models import Role
from apps.companies.models import Company

User = get_user_model()


class Command(BaseCommand):
    help = "Create a demo user for development. Optionally link to a company."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            type=str,
            default="admin@demo.com",
            help="User email (default: admin@demo.com)",
        )
        parser.add_argument(
            "--password",
            type=str,
            default="admin123!",
            help="User password (default: admin123!)",
        )
        parser.add_argument(
            "--scope",
            type=str,
            choices=["platform", "company"],
            default="platform",
            help="User scope (default: platform)",
        )
        parser.add_argument(
            "--company-subdomain",
            type=str,
            default=None,
            help="Subdomain of the company to link the user to.",
        )
        parser.add_argument(
            "--superuser",
            action="store_true",
            default=False,
            help="Create as superuser",
        )
        parser.add_argument(
            "--role",
            type=str,
            default=None,
            help="Role code to assign (e.g. platform_super_admin, company_admin)",
        )

    def handle(self, *args, **options):
        email = options["email"]
        password = options["password"]
        scope = options["scope"]
        subdomain = options["company_subdomain"]
        is_superuser = options["superuser"]
        role_code = options["role"]

        company = None
        if subdomain:
            try:
                company = Company.objects.get(subdomain=subdomain)
            except Company.DoesNotExist:
                self.stderr.write(self.style.ERROR(
                    f'Company with subdomain "{subdomain}" not found. Create it first.'
                ))
                return

        role = None
        if role_code:
            try:
                role = Role.objects.get(code=role_code)
            except Role.DoesNotExist:
                self.stderr.write(self.style.ERROR(
                    f'Role "{role_code}" not found. Run seed_roles first.'
                ))
                return

        if User.objects.filter(email=email).exists():
            # Update existing user to match requested settings
            user = User.objects.get(email=email)
            updated_fields = []
            if company and user.company != company:
                user.company = company
                updated_fields.append("company")
            if user.user_scope != scope:
                user.user_scope = scope
                updated_fields.append("user_scope")
            if role and user.role != role:
                user.role = role
                updated_fields.append("role")
            if is_superuser and not user.is_superuser:
                user.is_superuser = True
                user.is_staff = True
                updated_fields.append("is_superuser")
                updated_fields.append("is_staff")
            if updated_fields:
                user.save(update_fields=updated_fields)
                self.stdout.write(self.style.SUCCESS(
                    f'Updated user "{email}": {", ".join(updated_fields)}'
                ))
            else:
                self.stdout.write(self.style.WARNING(
                    f'User "{email}" already exists — no changes needed.'
                ))
            return

        if is_superuser:
            user = User.objects.create_superuser(
                email=email,
                password=password,
                first_name="Admin",
                last_name="User",
                company=company,
                user_scope=scope,
                role=role,
            )
        else:
            user = User.objects.create_user(
                email=email,
                password=password,
                first_name="Demo",
                last_name="User",
                company=company,
                user_scope=scope,
                role=role,
            )

        self.stdout.write(self.style.SUCCESS(
            f'Created {"superuser" if is_superuser else "user"} "{user.email}" '
            f"(id={user.id}, scope={scope}, company={company})"
        ))
