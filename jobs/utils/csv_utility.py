import math
from jobs.models import Category, CategoryType, SegregationType, CategoryUnitPrice
from jobs.utils import create_slots


def _parse_execution_time(value: str) -> tuple[int, str]:
    """
    Returns a tuple of (numeric_value, unit) where unit is 'minutes' or 'hours'.
    If value can't be parsed, returns (0, 'hours').
    """
    if value is None:
        return 0, "hours"
    s = str(value).strip().lower()
    if not s:
        return 0, "hours"
    # Examples: "2 hrs", "3.5 hrs", "45 mins"
    try:
        numeric = float("".join([c for c in s if (c.isdigit() or c == ".")]))
        if "min" in s:
            return int(math.ceil(numeric)), "minutes"
        else:
            return int(math.ceil(numeric)), "hours"
    except Exception:
        return 0, "hours"


def _pick_child_category_type(parent_ct: CategoryType) -> CategoryType:
    # Use the first allowed child type if configured; else fallback to any existing type
    try:
        allowed = parent_ct.allowed_types_as_parent.first()
        if allowed and hasattr(allowed, "child_entity_type"):
            return allowed.child_entity_type
    except Exception:
        pass
    return CategoryType.objects.first()


def batch_slot(segregation_list: list, batch_size: int) -> None:
    from celery import group

    tasks = []
    for i in range(0, len(segregation_list), batch_size):
        batch = segregation_list[i : i + batch_size]
        tasks.append(create_slots.s(batch))

    job = group(tasks)
    result = job.apply_async()

    print(f"Dispatched {len(tasks)} batches to Celery.")

    return result
