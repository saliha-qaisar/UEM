from jobs.enums import FrequencyPattern
from datetime import date
from dateutil.relativedelta import relativedelta


def validate_frequency_alignment(frequency_type, visit_count, validity):
    """
    Validate that the visit_count matches the package frequency and duration.
    For example:
        - Weekly: duration=4 weeks, visit_count should ≈ 4
        - Bi-Weekly: duration=8 weeks, visit_count should ≈ 4
        - Twice a Week: duration=4 weeks, visit_count ≈ 8
    """
    if not frequency_type or not visit_count or not validity:
        raise Exception("Frequency type, visit count, and duration are required.")

    expected_visits = 0

    if frequency_type == FrequencyPattern.ONE_TIME.value:
        expected_visits = 1
    elif frequency_type == FrequencyPattern.WEEKLY.value:
        expected_visits = validity
    elif frequency_type == FrequencyPattern.BI_WEEKLY.value:
        expected_visits = validity // 2
    elif frequency_type == FrequencyPattern.TWICE_WEEK.value:
        expected_visits = validity * 2
    elif frequency_type == FrequencyPattern.MONTHLY.value:
        expected_visits = validity

    if visit_count != expected_visits:
        raise Exception(
            f"Visit count ({visit_count}) does not match expected visits ({expected_visits}) "
            f"for {frequency_type} plan of {validity} duration."
        )


def validate_pricing(flat_price, total_price, discount):
    """
    Validate that flat_price is logically consistent after discount.
    For example:
    - discounted price = total_price - (total_price * discount / 100)
    - flat_price should match or be slightly below discounted price.
    """
    if total_price <= 0:
        raise Exception("Total price must be greater than zero.")

    expected_flat = total_price - (total_price * discount / 100)

    # allow small rounding difference
    if abs(flat_price - expected_flat) > 1:
        raise Exception(
            f"Flat price ({flat_price}) does not match discounted total ({expected_flat:.2f})."
        )


from rest_framework.exceptions import ValidationError


def validate_services(services):
    """
    Validates that 'services' is a list of dicts with the required keys and valid values.
    Expected format:
    [
        {
            "segregation_id": <int>,
            "duration_hours": <int>,
            "workers_count": <int>
        },
        ...
    ]
    """
    if not isinstance(services, list):
        raise ValidationError("'services' must be a list of objects.")

    for idx, service in enumerate(services, start=1):
        if not isinstance(service, dict):
            raise ValidationError(
                f"Service #{idx} must be an object, not {type(service).__name__}."
            )

        required_fields = ["segregation_id", "duration_hours", "workers_count"]
        missing_fields = [f for f in required_fields if f not in service]
        if missing_fields:
            raise ValidationError(
                f"Service #{idx} missing fields: {', '.join(missing_fields)}"
            )

        # Validate individual fields
        segregation = service["segregation_id"]
        duration_hours = service["duration_hours"]
        workers_count = service["workers_count"]

        if not isinstance(segregation, int) or segregation <= 0:
            raise ValidationError(
                f"Service #{idx}: 'segregation_id' must be a positive integer."
            )

        if not isinstance(duration_hours, int) or duration_hours <= 0:
            raise ValidationError(
                f"Service #{idx}: 'duration_hours' must be a positive integer."
            )

        if not isinstance(workers_count, int) or workers_count <= 0:
            raise ValidationError(
                f"Service #{idx}: 'workers_count' must be a positive integer."
            )

    return services  # Return validated data


from datetime import timedelta

from users.enums import LeavesTypesStatus


def get_valid_dates_excluding_holidays(
    package, first_date=None, exclude_weekends=False
):
    """
    Returns all valid dates between start_date and end_date (inclusive),
    excluding public holidays (and optionally weekends).
    """
    from users.models import Holiday

    increment_count = 14
    start_date = date.today() + relativedelta(days=1)
    if package.frequency_type in [
        FrequencyPattern.ONE_TIME.value,
        FrequencyPattern.MONTHLY.value,
        FrequencyPattern.BI_WEEKLY.value,
    ]:

        end_date = start_date + relativedelta(days=increment_count)
    if package.frequency_type == FrequencyPattern.TWICE_WEEK.value:
        week_end = start_date + relativedelta(days=6)

        if first_date:
            current_first_date = date.fromisoformat(first_date)
            days_left_in_window = (week_end - current_first_date).days

            increment_count = min(4, max(days_left_in_window, 0))
            start_date = date.fromisoformat(first_date) + relativedelta(days=1)
        else:

            increment_count = 4

        end_date = start_date + relativedelta(days=increment_count)

    else:
        increment_count = 7
        end_date = start_date + relativedelta(days=increment_count)
    holidays = Holiday.objects.filter(
        status=LeavesTypesStatus.ACTIVE.value,
        start_date__lte=end_date,
        end_date__gte=start_date,
    )

    holiday_dates = set()
    for holiday in holidays:
        current = holiday.start_date
        while current <= holiday.end_date:
            holiday_dates.add(current)
            current += timedelta(days=1)

    valid_dates = []
    current = start_date
    while current <= end_date:
        if current not in holiday_dates:
            if not exclude_weekends or current.weekday() < 5:
                valid_dates.append(current)
        current += timedelta(days=1)

    return valid_dates, increment_count
