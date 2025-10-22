from datetime import date
from users.enums import AvailedLeavesStatus
from users.models.availed_leave import AvailedLeave

from django.db.models import Q


def check_leaves_overlap(
    start_date: date, end_date: date, user, leave_type, exclude_id=None
) -> bool:
    """
    Check if the provided date range (start_date to end_date) overlaps with any existing public holiday
    in the database.
    """
    query = AvailedLeave.objects.filter(
        assigned_leave__employee=user,
        assigned_leave__leave_type=leave_type,
        status__in=[
            AvailedLeavesStatus.PENDING.value,
            AvailedLeavesStatus.APPROVED.value,
        ],
    ).filter(Q(start_date__lte=end_date) & Q(end_date__gte=start_date))

    if exclude_id is not None:
        query = query.exclude(id=exclude_id)

    return query.exists()
