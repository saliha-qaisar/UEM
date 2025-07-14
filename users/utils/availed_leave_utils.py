from datetime import date

from django.db.models import Q

from users.enums.leaves_types_status import LeavesTypesStatus
from users.models.availed_leave import AvailedLeave


def check_leaves_overlap(start_date: date, end_date: date, exclude_id=None) -> bool:
    """
    Check if the provided date range (start_date to end_date) overlaps with any existing public holiday
    in the database.
    """

    query = AvailedLeave.objects.filter(
        Q(start_date__lte=end_date) & Q(end_date__gte=start_date)
    )
    if exclude_id is not None:
        query = query.exclude(id=exclude_id)

    if query.exists():
        return True

    return False
