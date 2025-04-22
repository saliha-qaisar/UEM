from datetime import date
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
