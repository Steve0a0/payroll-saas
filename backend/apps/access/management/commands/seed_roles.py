"""
Management command to seed standard roles and permissions.
Idempotent — safe to run multiple times.
"""
from django.core.management.base import BaseCommand

from apps.access.models import Permission, Role, RolePermission


# ---------------------------------------------------------------------------
# Permission definitions
# ---------------------------------------------------------------------------
PLATFORM_PERMISSIONS = [
    ("platform.companies.create", "Create companies"),
    ("platform.companies.read", "View all companies"),
    ("platform.companies.update", "Update any company"),
    ("platform.companies.suspend", "Suspend / reactivate companies"),
    ("platform.companies.disable", "Disable companies"),
    ("platform.users.read", "View all platform users"),
    ("platform.users.create", "Create platform users"),
    ("platform.users.update", "Update platform users"),
    ("platform.users.disable", "Disable platform users"),
    ("platform.invitations.create", "Send platform invitations"),
    ("platform.invitations.read", "View platform invitations"),
    ("platform.invitations.revoke", "Revoke platform invitations"),
    ("platform.audit.read", "View audit logs"),
    ("platform.settings.read", "View platform settings"),
    ("platform.settings.update", "Update platform settings"),
]

COMPANY_PERMISSIONS = [
    ("company.users.read", "View company users"),
    ("company.users.invite", "Invite users to company"),
    ("company.users.update", "Update company users"),
    ("company.users.disable", "Disable company users"),
    ("company.users.role.assign", "Assign roles to company users"),
    ("company.invitations.read", "View company invitations"),
    ("company.invitations.revoke", "Revoke company invitations"),
    ("company.invitations.resend", "Resend company invitations"),
    ("company.settings.read", "View company settings"),
    ("company.settings.update", "Update company settings"),
    ("company.profile.read", "View company profile"),
    ("company.profile.update", "Update company profile"),
    ("company.payroll.read", "View payroll data"),
    ("company.payroll.create", "Create payroll runs"),
    ("company.payroll.approve", "Approve payroll runs"),
    ("company.employees.read", "View employees"),
    ("company.employees.create", "Create employees"),
    ("company.employees.update", "Update employees"),
    ("company.reports.read", "View reports"),
    ("company.audit.read", "View company audit logs"),
]

# ---------------------------------------------------------------------------
# Role definitions: code → (name, scope, description, [perm codes])
# ---------------------------------------------------------------------------
PLATFORM_ROLES = {
    "platform_super_admin": (
        "Platform Super Admin",
        "platform",
        "Full access to all platform features.",
        [p[0] for p in PLATFORM_PERMISSIONS],  # all platform permissions
    ),
    "platform_support": (
        "Platform Support",
        "platform",
        "Read-only access with limited write for support tasks.",
        [
            "platform.companies.read",
            "platform.users.read",
            "platform.invitations.read",
            "platform.audit.read",
            "platform.settings.read",
        ],
    ),
    "platform_ops": (
        "Platform Operations",
        "platform",
        "Operational tasks — company management and user support.",
        [
            "platform.companies.create",
            "platform.companies.read",
            "platform.companies.update",
            "platform.companies.suspend",
            "platform.users.read",
            "platform.users.create",
            "platform.users.update",
            "platform.invitations.create",
            "platform.invitations.read",
            "platform.invitations.revoke",
            "platform.audit.read",
            "platform.settings.read",
        ],
    ),
    "platform_readonly": (
        "Platform Read-Only",
        "platform",
        "Read-only access across the platform.",
        [
            "platform.companies.read",
            "platform.users.read",
            "platform.invitations.read",
            "platform.audit.read",
            "platform.settings.read",
        ],
    ),
}

COMPANY_ROLES = {
    "company_admin": (
        "Company Admin",
        "company",
        "Full access to all company features.",
        [p[0] for p in COMPANY_PERMISSIONS],  # all company permissions
    ),
    "hr": (
        "HR",
        "company",
        "Human resources — manage employees and view payroll.",
        [
            "company.users.read",
            "company.users.invite",
            "company.users.update",
            "company.invitations.read",
            "company.invitations.resend",
            "company.profile.read",
            "company.employees.read",
            "company.employees.create",
            "company.employees.update",
            "company.payroll.read",
            "company.reports.read",
            "company.audit.read",
        ],
    ),
    "payroll_admin": (
        "Payroll Admin",
        "company",
        "Manage payroll runs and employee compensation.",
        [
            "company.users.read",
            "company.profile.read",
            "company.payroll.read",
            "company.payroll.create",
            "company.payroll.approve",
            "company.employees.read",
            "company.employees.update",
            "company.reports.read",
            "company.audit.read",
        ],
    ),
    "finance": (
        "Finance",
        "company",
        "View financial and payroll data, approve payrolls.",
        [
            "company.profile.read",
            "company.payroll.read",
            "company.payroll.approve",
            "company.employees.read",
            "company.reports.read",
            "company.audit.read",
        ],
    ),
    "viewer": (
        "Viewer",
        "company",
        "Read-only access to company data.",
        [
            "company.users.read",
            "company.profile.read",
            "company.employees.read",
            "company.payroll.read",
            "company.reports.read",
        ],
    ),
}


class Command(BaseCommand):
    help = "Seed standard roles and permissions. Idempotent."

    def handle(self, *args, **options):
        self._seed_permissions()
        self._seed_roles(PLATFORM_ROLES)
        self._seed_roles(COMPANY_ROLES)
        self.stdout.write(self.style.SUCCESS("✓ Roles and permissions seeded."))

    def _seed_permissions(self):
        for code, name in PLATFORM_PERMISSIONS:
            obj, created = Permission.objects.update_or_create(
                code=code,
                defaults={"name": name, "scope": Permission.Scope.PLATFORM},
            )
            tag = "CREATED" if created else "EXISTS"
            self.stdout.write(f"  [{tag}] Permission: {code}")

        for code, name in COMPANY_PERMISSIONS:
            obj, created = Permission.objects.update_or_create(
                code=code,
                defaults={"name": name, "scope": Permission.Scope.COMPANY},
            )
            tag = "CREATED" if created else "EXISTS"
            self.stdout.write(f"  [{tag}] Permission: {code}")

    def _seed_roles(self, role_map: dict):
        for code, (name, scope, description, perm_codes) in role_map.items():
            role, created = Role.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "scope": scope,
                    "description": description,
                    "is_system_role": True,
                },
            )
            tag = "CREATED" if created else "EXISTS"
            self.stdout.write(f"  [{tag}] Role: {code}")

            # Sync permissions
            permissions = Permission.objects.filter(code__in=perm_codes)
            current = set(role.permissions.values_list("code", flat=True))
            desired = set(perm_codes)

            # Add missing
            to_add = permissions.filter(code__in=desired - current)
            for perm in to_add:
                RolePermission.objects.get_or_create(role=role, permission=perm)

            # Remove stale
            stale = current - desired
            if stale:
                RolePermission.objects.filter(
                    role=role, permission__code__in=stale
                ).delete()
