"""
Validators for compensation data.
"""
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db.models import Q


def validate_structure_lines(lines_data) -> None:
    """
    Validate structure lines before creation/update.

    Rules:
    1. No duplicate components in the same structure.
    2. Each line must have a valid calc_type (flat, pct_ctc, pct_basic).
    3. If any line uses pct_basic, a 'basic' category component must exist
       among the lines.
    4. For pure pct_ctc structures, total should be between 95% and 105%
       (soft sanity check — warn-level, not a hard block).
    5. At least one earning component must be present.
    """
    from .models import SalaryComponent, SalaryStructureLine

    if not lines_data:
        return

    valid_calc_types = {c[0] for c in SalaryStructureLine.CalcType.choices}

    # Collect component IDs & check for duplicates
    component_ids = []
    has_basic = False
    has_pct_basic = False
    has_earning = False

    for line in lines_data:
        comp_id = line.get("component")
        if hasattr(comp_id, "pk"):
            comp_id = comp_id.pk

        if comp_id in component_ids:
            raise ValidationError("Duplicate component in structure lines.")
        component_ids.append(comp_id)

        calc_type = line.get("calc_type", "pct_ctc")
        if calc_type not in valid_calc_types:
            raise ValidationError(
                f"Invalid calculation type: {calc_type}. "
                f"Supported types: {', '.join(valid_calc_types)}"
            )

        if calc_type == "pct_basic":
            has_pct_basic = True

    # Load components to check categories and types
    if component_ids:
        components = {
            str(c.pk): c
            for c in SalaryComponent.objects.filter(pk__in=component_ids)
        }
        for comp_id in component_ids:
            comp = components.get(str(comp_id))
            if comp:
                if comp.category == SalaryComponent.Category.BASIC:
                    has_basic = True
                if comp.component_type == SalaryComponent.ComponentType.EARNING:
                    has_earning = True

    # Rule 3: pct_basic requires a basic component
    if has_pct_basic and not has_basic:
        raise ValidationError(
            "Lines use '% of Basic' but no Basic-category component is included in the structure."
        )

    # Rule 5: at least one earning
    if not has_earning:
        raise ValidationError(
            "Structure must include at least one earning component."
        )

    # Rule 4: sanity check for pure pct_ctc
    calc_types_used = {line.get("calc_type", "pct_ctc") for line in lines_data}
    if calc_types_used == {"pct_ctc"}:
        total = sum(Decimal(str(line.get("value", 0))) for line in lines_data)
        if total < Decimal("95") or total > Decimal("105"):
            raise ValidationError(
                f"CTC percentage lines sum to {total}% — expected roughly 100%. "
                f"Please review component percentages."
            )


def validate_no_overlapping_assignments(employee, effective_from, effective_to=None, exclude_pk=None):
    """
    Ensure no two active *closed-range* assignments overlap for the same
    employee.  Open-ended assignments are allowed to exist because the
    service layer auto-closes them before creating the new one.

    This validator catches true hard overlaps where both existing and new
    assignments have explicit date ranges that overlap.
    """
    from .models import EmployeeSalaryAssignment

    qs = EmployeeSalaryAssignment.objects.filter(
        employee=employee,
        is_active=True,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)

    for existing in qs:
        existing_start = existing.effective_from
        existing_end = existing.effective_to

        # Skip open-ended existing assignments — the service auto-closes them
        if existing_end is None:
            continue

        # New assignment is open-ended — only overlap if new starts within
        # an existing closed range
        if effective_to is None:
            if effective_from < existing_end:
                raise ValidationError(
                    f"New assignment starting {effective_from} overlaps with "
                    f"existing assignment ({existing_start} – {existing_end})."
                )
            continue

        # Both have explicit ranges — check for overlap
        if effective_from < existing_end and effective_to > existing_start:
            raise ValidationError(
                f"Assignment ({effective_from} – {effective_to}) overlaps with "
                f"existing assignment ({existing_start} – {existing_end})."
            )
