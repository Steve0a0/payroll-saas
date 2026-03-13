"""
Seed claim types and sample claims for demo / development.

Usage:
    python manage.py seed_claims
"""
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.companies.models import Company
from apps.employees.models import Employee
from apps.claims.models import (
    Claim,
    ClaimActionLog,
    ClaimStatus,
    ClaimType,
    ClaimAction,
    Taxability,
)


CLAIM_TYPES = [
    {
        "code": "TRAVEL",
        "name": "Travel & Conveyance",
        "taxability": Taxability.NON_TAXABLE,
        "max_amount_per_claim": Decimal("50000.00"),
        "requires_receipt": True,
    },
    {
        "code": "MEALS",
        "name": "Meals & Entertainment",
        "taxability": Taxability.TAXABLE,
        "max_amount_per_claim": Decimal("5000.00"),
        "requires_receipt": True,
    },
    {
        "code": "FUEL",
        "name": "Fuel Reimbursement",
        "taxability": Taxability.NON_TAXABLE,
        "max_amount_per_claim": Decimal("10000.00"),
        "requires_receipt": False,
    },
    {
        "code": "MEDICAL",
        "name": "Medical Expenses",
        "taxability": Taxability.NON_TAXABLE,
        "max_amount_per_claim": Decimal("100000.00"),
        "requires_receipt": True,
    },
    {
        "code": "PHONE",
        "name": "Telephone & Internet",
        "taxability": Taxability.PARTIAL,
        "max_amount_per_claim": Decimal("3000.00"),
        "requires_receipt": True,
    },
    {
        "code": "BOOKS",
        "name": "Books & Periodicals",
        "taxability": Taxability.NON_TAXABLE,
        "max_amount_per_claim": Decimal("5000.00"),
        "requires_receipt": True,
    },
]


SAMPLE_CLAIMS = [
    {
        "type_code": "TRAVEL",
        "title": "Client visit – Bangalore",
        "amount": Decimal("12500.00"),
        "status": ClaimStatus.SUBMITTED,
        "days_ago": 5,
    },
    {
        "type_code": "MEALS",
        "title": "Team lunch – project kickoff",
        "amount": Decimal("3200.00"),
        "status": ClaimStatus.DRAFT,
        "days_ago": 2,
    },
    {
        "type_code": "FUEL",
        "title": "Fuel – June 2025",
        "amount": Decimal("4500.00"),
        "status": ClaimStatus.APPROVED,
        "approved_amount": Decimal("4500.00"),
        "days_ago": 10,
    },
    {
        "type_code": "MEDICAL",
        "title": "Annual health check-up",
        "amount": Decimal("8000.00"),
        "status": ClaimStatus.REJECTED,
        "rejection_reason": "Missing itemised receipt.",
        "days_ago": 15,
    },
]


class Command(BaseCommand):
    help = "Seed claim types and sample claims for demo / development."

    def handle(self, *args, **options):
        company = Company.objects.filter(status="active").first()
        if not company:
            self.stderr.write("No active company found. Run seed_all first.")
            return

        self.stdout.write(f"Seeding claims for {company.name}...")

        # ---- Claim Types ----
        for ct_data in CLAIM_TYPES:
            obj, created = ClaimType.objects.update_or_create(
                company=company,
                code=ct_data["code"],
                defaults=ct_data,
            )
            tag = "created" if created else "updated"
            self.stdout.write(f"  ClaimType {obj.code}: {tag}")

        # ---- Sample Claims ----
        employee = Employee.objects.filter(company=company).first()
        if not employee:
            self.stdout.write(
                self.style.WARNING("  No employees found — skipping sample claims.")
            )
            return

        for sc in SAMPLE_CLAIMS:
            claim_type = ClaimType.objects.get(
                company=company, code=sc["type_code"],
            )
            claim, created = Claim.objects.get_or_create(
                company=company,
                employee=employee,
                claim_type=claim_type,
                title=sc["title"],
                defaults={
                    "claim_date": date.today() - timedelta(days=sc["days_ago"]),
                    "claimed_amount": sc["amount"],
                    "status": sc["status"],
                    "approved_amount": sc.get("approved_amount"),
                    "rejection_reason": sc.get("rejection_reason", ""),
                },
            )
            if created:
                ClaimActionLog.objects.create(
                    company=company,
                    claim=claim,
                    action=ClaimAction.CREATED,
                    to_status=ClaimStatus.DRAFT,
                )
                if sc["status"] != ClaimStatus.DRAFT:
                    ClaimActionLog.objects.create(
                        company=company,
                        claim=claim,
                        action=sc["status"],
                        from_status=ClaimStatus.DRAFT,
                        to_status=sc["status"],
                    )
                tag = "created"
            else:
                tag = "exists"
            self.stdout.write(f"  Claim '{sc['title']}': {tag}")

        self.stdout.write(self.style.SUCCESS("Done — claims seed complete."))
