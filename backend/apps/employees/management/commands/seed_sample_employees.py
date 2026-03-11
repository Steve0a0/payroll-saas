"""
Management command: seed_sample_employees

Creates sample employees for dev/test purposes.
Usage:
    python manage.py seed_sample_employees --company-subdomain mycompany
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.companies.models import Company
from apps.employees.models import Department, Designation, Employee, Grade, Location


SAMPLE_DEPARTMENTS = [
    {"name": "Engineering", "code": "ENG"},
    {"name": "Human Resources", "code": "HR"},
    {"name": "Finance", "code": "FIN"},
    {"name": "Sales", "code": "SALES"},
    {"name": "Operations", "code": "OPS"},
]

SAMPLE_DESIGNATIONS = [
    {"name": "Software Engineer", "code": "SWE", "level": 3},
    {"name": "Senior Software Engineer", "code": "SSE", "level": 5},
    {"name": "Engineering Manager", "code": "EM", "level": 7},
    {"name": "HR Manager", "code": "HRM", "level": 7},
    {"name": "Accountant", "code": "ACC", "level": 4},
    {"name": "Sales Executive", "code": "SE", "level": 3},
]

SAMPLE_GRADES = [
    {"name": "Grade I", "code": "G1", "rank": 1},
    {"name": "Grade II", "code": "G2", "rank": 2},
    {"name": "Grade III", "code": "G3", "rank": 3},
    {"name": "Grade IV", "code": "G4", "rank": 4},
    {"name": "Grade V", "code": "G5", "rank": 5},
]

SAMPLE_LOCATIONS = [
    {"name": "Head Office - Mumbai", "code": "HO-MUM", "city": "Mumbai", "state": "Maharashtra"},
    {"name": "Branch - Bangalore", "code": "BR-BLR", "city": "Bangalore", "state": "Karnataka"},
]

SAMPLE_EMPLOYEES = [
    {
        "employee_id": "EMP001", "first_name": "Rahul",
        "last_name": "Sharma", "work_email": "rahul@example.com",
        "dept_code": "ENG", "desig_code": "SSE", "grade_code": "G3",
        "doj": "2022-03-15", "status": "active",
    },
    {
        "employee_id": "EMP002", "first_name": "Priya",
        "last_name": "Patel", "work_email": "priya@example.com",
        "dept_code": "ENG", "desig_code": "SWE", "grade_code": "G2",
        "doj": "2023-01-10", "status": "active",
    },
    {
        "employee_id": "EMP003", "first_name": "Amit",
        "last_name": "Kumar", "work_email": "amit@example.com",
        "dept_code": "HR", "desig_code": "HRM", "grade_code": "G4",
        "doj": "2021-07-01", "status": "active",
    },
    {
        "employee_id": "EMP004", "first_name": "Sneha",
        "last_name": "Gupta", "work_email": "sneha@example.com",
        "dept_code": "FIN", "desig_code": "ACC", "grade_code": "G2",
        "doj": "2023-06-15", "status": "active",
    },
    {
        "employee_id": "EMP005", "first_name": "Vikram",
        "last_name": "Singh", "work_email": "vikram@example.com",
        "dept_code": "SALES", "desig_code": "SE", "grade_code": "G1",
        "doj": "2024-01-05", "status": "draft",
    },
]


class Command(BaseCommand):
    help = "Seed sample departments, designations, grades, locations, and employees."

    def add_arguments(self, parser):
        parser.add_argument(
            "--company-subdomain",
            type=str,
            required=True,
            help="Subdomain of the company to seed data for.",
        )

    def handle(self, *args, **options):
        subdomain = options["company_subdomain"]
        try:
            company = Company.objects.get(subdomain=subdomain)
        except Company.DoesNotExist:
            raise CommandError(f"Company with subdomain '{subdomain}' not found.")

        # Departments
        depts = {}
        for d in SAMPLE_DEPARTMENTS:
            obj, _ = Department.objects.get_or_create(company=company, code=d["code"], defaults={"name": d["name"]})
            depts[d["code"]] = obj

        # Designations
        desigs = {}
        for d in SAMPLE_DESIGNATIONS:
            obj, _ = Designation.objects.get_or_create(
                company=company, code=d["code"],
                defaults={"name": d["name"], "level": d["level"]},
            )
            desigs[d["code"]] = obj

        # Grades
        grades = {}
        for g in SAMPLE_GRADES:
            obj, _ = Grade.objects.get_or_create(
                company=company, code=g["code"],
                defaults={"name": g["name"], "rank": g["rank"]},
            )
            grades[g["code"]] = obj

        # Locations
        for loc in SAMPLE_LOCATIONS:
            Location.objects.get_or_create(
                company=company, code=loc["code"],
                defaults={"name": loc["name"], "city": loc["city"], "state": loc["state"]},
            )

        # Employees
        created = 0
        for e in SAMPLE_EMPLOYEES:
            _, is_new = Employee.objects.get_or_create(
                company=company,
                employee_id=e["employee_id"],
                defaults={
                    "first_name": e["first_name"],
                    "last_name": e["last_name"],
                    "work_email": e["work_email"],
                    "department": depts.get(e["dept_code"]),
                    "designation": desigs.get(e["desig_code"]),
                    "grade": grades.get(e["grade_code"]),
                    "date_of_joining": date.fromisoformat(e["doj"]),
                    "status": e["status"],
                },
            )
            if is_new:
                created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded: {len(SAMPLE_DEPARTMENTS)} depts, "
                f"{len(SAMPLE_DESIGNATIONS)} designations, "
                f"{len(SAMPLE_GRADES)} grades, "
                f"{len(SAMPLE_LOCATIONS)} locations, "
                f"{created} new employees for '{company.name}'."
            )
        )
