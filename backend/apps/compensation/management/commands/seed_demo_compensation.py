"""
Management command: seed_demo_compensation

Creates demo salary structures and assigns them to seeded employees.
Must be run AFTER seed_salary_components and seed_sample_employees.

Usage:
    python manage.py seed_demo_compensation --company-subdomain mycompany
"""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from apps.companies.models import Company
from apps.compensation.models import SalaryComponent, SalaryStructure, SalaryStructureLine
from apps.compensation.services import assign_salary_structure
from apps.employees.models import Employee


# Structure definitions: name, code, lines as (component_code, calc_type, value, sort_order)
STRUCTURES = [
    {
        "name": "Standard CTC - Engineering",
        "code": "STD_ENG",
        "lines": [
            ("BASIC", "pct_ctc", "40.00", 1),
            ("HRA", "pct_basic", "50.00", 2),
            ("SA", "pct_ctc", "36.00", 3),
            ("CONV", "pct_ctc", "4.00", 4),
            ("MED", "pct_ctc", "3.00", 5),
            ("LTA", "pct_ctc", "5.00", 6),
            ("PF_EMP", "pct_basic", "12.00", 7),
            ("PF_ER", "pct_basic", "12.00", 8),
        ],
    },
    {
        "name": "Standard CTC - Non-Tech",
        "code": "STD_GEN",
        "lines": [
            ("BASIC", "pct_ctc", "45.00", 1),
            ("HRA", "pct_basic", "40.00", 2),
            ("SA", "pct_ctc", "27.00", 3),
            ("DA", "pct_basic", "5.00", 4),
            ("CONV", "pct_ctc", "3.00", 5),
            ("MED", "pct_ctc", "3.00", 6),
            ("LTA", "pct_ctc", "4.00", 7),
            ("PF_EMP", "pct_basic", "12.00", 8),
            ("PF_ER", "pct_basic", "12.00", 9),
        ],
    },
]

# Assignments: employee_id → (structure_code, annual_ctc, effective_from)
ASSIGNMENTS = [
    ("EMP001", "STD_ENG", "1800000", "2022-03-15"),
    ("EMP002", "STD_ENG", "1200000", "2023-01-10"),
    ("EMP003", "STD_GEN", "2000000", "2021-07-01"),
    ("EMP004", "STD_GEN", "900000", "2023-06-15"),
    ("EMP005", "STD_ENG", "800000", "2024-01-05"),
]


class Command(BaseCommand):
    help = "Seed demo salary structures and assign them to sample employees."

    def add_arguments(self, parser):
        parser.add_argument(
            "--company-subdomain",
            type=str,
            required=True,
            help="Subdomain of the company to seed compensation for.",
        )

    def handle(self, *args, **options):
        subdomain = options["company_subdomain"]
        try:
            company = Company.objects.get(subdomain=subdomain)
        except Company.DoesNotExist:
            raise CommandError(f"Company with subdomain '{subdomain}' not found.")

        # Build component lookup
        components = {
            c.code: c
            for c in SalaryComponent.objects.filter(company=company)
        }
        if not components:
            raise CommandError(
                "No salary components found. Run seed_salary_components first."
            )

        # Create structures
        structures = {}
        for sdef in STRUCTURES:
            struct, created = SalaryStructure.objects.get_or_create(
                company=company,
                code=sdef["code"],
                defaults={"name": sdef["name"]},
            )
            if created:
                for comp_code, calc_type, value, sort_order in sdef["lines"]:
                    if comp_code not in components:
                        self.stderr.write(
                            self.style.WARNING(
                                f"  Component {comp_code} not found, skipping line."
                            )
                        )
                        continue
                    SalaryStructureLine.objects.create(
                        structure=struct,
                        component=components[comp_code],
                        calc_type=calc_type,
                        value=Decimal(value),
                        sort_order=sort_order,
                    )
                self.stdout.write(f"  Created structure: {struct.name} ({struct.lines.count()} lines)")
            else:
                self.stdout.write(f"  Structure already exists: {struct.name}")
            structures[sdef["code"]] = struct

        # Assign to employees
        assigned = 0
        skipped = 0
        for emp_id, struct_code, ctc, eff_from in ASSIGNMENTS:
            try:
                employee = Employee.objects.get(
                    company=company, employee_id=emp_id,
                )
            except Employee.DoesNotExist:
                self.stderr.write(
                    self.style.WARNING(
                        f"  Employee {emp_id} not found, skipping."
                    )
                )
                skipped += 1
                continue

            if struct_code not in structures:
                self.stderr.write(
                    self.style.WARNING(
                        f"  Structure {struct_code} not found, skipping."
                    )
                )
                skipped += 1
                continue

            # Check if already assigned
            from apps.compensation.models import EmployeeSalaryAssignment
            if EmployeeSalaryAssignment.objects.filter(
                employee=employee, is_active=True,
            ).exists():
                self.stdout.write(f"  {emp_id} already has assignment, skipping.")
                skipped += 1
                continue

            assign_salary_structure(
                employee=employee,
                structure=structures[struct_code],
                annual_ctc=Decimal(ctc),
                effective_from=date.fromisoformat(eff_from),
                reason="Initial assignment (demo seed)",
            )
            assigned += 1
            self.stdout.write(f"  Assigned {struct_code} to {emp_id} @ CTC {ctc}")

        self.stdout.write(
            self.style.SUCCESS(
                f"\nDone: {assigned} assignments created, {skipped} skipped."
            )
        )
