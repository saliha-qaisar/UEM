from datetime import date

from django.db.models import Q

from users.enums.leaves_types_status import LeavesTypesStatus
from users.models.holiday import Holiday


def check_holiday(selected_date):

    if selected_date is None or not isinstance(selected_date, date):
        return False
    holiday = Holiday.objects.filter(
        start_date__lte=selected_date, end_date__gte=selected_date
    ).first()
    if holiday and holiday.status == LeavesTypesStatus.ACTIVE.value:
        return True
    return False


def check_date_overlap(start_date: date, end_date: date, exclude_id=None) -> bool:
    """
    Check if the provided date range (start_date to end_date) overlaps with any existing public holiday
    in the database.
    """

    query = Holiday.objects.filter(status=LeavesTypesStatus.ACTIVE.value).filter(
        Q(start_date__lte=end_date) & Q(end_date__gte=start_date)
    )
    if exclude_id is not None:
        query = query.exclude(id=exclude_id)

    if query.exists():
        return True

    return False
