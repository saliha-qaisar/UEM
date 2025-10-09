import re
import os
import pandas as pd
from datetime import datetime
from django.core.exceptions import ValidationError
from typing import Tuple, Optional
from users.enums import EmployeePaymentType


def parse_shifts(service_days: str, service_time: str):

    # Validate inputs
    if not service_days or not service_time:
        return {}

    each_day = [service_day.strip().lower() for service_day in service_days.split()]
    if len(each_day) != 2:
        return {}

    time_pattern = re.compile(
        r"(\d{1,2}:\d{2})\s*(am|pm)\s*to\s*(\d{1,2}:\d{2})\s*(am|pm)"
    )
    match = time_pattern.search(service_time.lower())
    if not match:
        return {}

    # days mapping
    days = {
        "mon": "monday",
        "tue": "tuesday",
        "wed": "wednesday",
        "thu": "thursday",
        "fri": "friday",
        "sat": "saturday",
        "sun": "sunday",
    }

    start_day, end_day = each_day[0][:3], each_day[1][:3]
    if start_day not in days or end_day not in days:
        return {}

    start_day = days[start_day]
    end_day = days[end_day]

    days = list(days.values())
    shifts = {day: [] for day in days}

    start_time, start_period, end_time, end_period = match.groups()
    time_range = f"{start_time}{start_period.upper()} - {end_time}{end_period.upper()}"

    # Handle wrapping around the week (e.g., Fri → Mon)
    start_idx = days.index(start_day)
    end_idx = days.index(end_day)

    if start_idx <= end_idx:
        target_days = days[start_idx : end_idx + 1]
    else:
        target_days = days[start_idx:] + days[: end_idx + 1]

    for day in target_days:
        shifts[day] = [time_range]

    return shifts


def get_or_create_skills(skillset_str, skill_model):
    skills = []

    if pd.notna(skillset_str) and str(skillset_str).strip():
        skill_names = [
            skill.strip() for skill in str(skillset_str).split(",") if skill.strip()
        ]

        for skill_name in skill_names:
            skill, created = skill_model.objects.get_or_create(
                name=skill_name, defaults={"description": "", "is_active": True}
            )
            skills.append(skill)

    return skills


def validate_payment_details(
    payment_type: str, commission: str, base_salary: str, row_number: int
) -> Tuple[Optional[str], Optional[float], Optional[float], Optional[str]]:
    payment_error = None
    commission_value = None
    base_salary_value = None

    try:
        payment_type = str(payment_type).strip()
        if not payment_type:
            raise ValidationError(f"Row {row_number}: Payment Type is required")

        valid_payment_types = [pt.value for pt in EmployeePaymentType]
        if payment_type not in valid_payment_types:
            raise ValidationError(
                f"Row {row_number}: Invalid Payment Type. Must be one of: {', '.join(valid_payment_types)}"
            )

        if payment_type in [
            EmployeePaymentType.HOURLY.value,
            EmployeePaymentType.PER_DAY.value,
            EmployeePaymentType.MONTHLY.value,
        ]:
            try:
                base_salary_value = float(str(base_salary).strip())
                if base_salary_value < 0:
                    raise ValidationError(
                        f"Row {row_number}: Base Salary must be non-negative for payment type '{payment_type}'."
                    )
            except (ValueError, TypeError):
                raise ValidationError(
                    f"Row {row_number}: Base Salary must be a valid number for payment type '{payment_type}'."
                )

        elif payment_type == EmployeePaymentType.PERCENTAGE_PER_JOB.value:
            try:
                commission_value = float(str(commission).strip())
                if commission_value < 0:
                    raise ValidationError(
                        f"Row {row_number}: Commission must be non-negative for payment type '{payment_type}'."
                    )
            except (ValueError, TypeError):
                raise ValidationError(
                    f"Row {row_number}: Commission must be a valid number for payment type '{payment_type}'."
                )

        return payment_type, commission_value, base_salary_value, payment_error

    except ValidationError as e:
        return None, None, None, str(e)


def validate_phone_number(
    phone: str, row_number: int, kind: str = "service_provider"
) -> Optional[str]:
    from users.models import ServiceProvider, Employee

    phone = str(phone).strip()
    if not phone:
        return f"Row {row_number}: Phone is required."

    phone_clean = re.sub(r"[\s\-\(\)]", "", phone)
    if phone_clean.startswith("+"):
        phone_clean = phone_clean[1:]

    if not phone_clean.isnumeric():
        return f"Row {row_number}: Phone number must contain only digits."

    if kind == "service_provider":
        if ServiceProvider.objects.filter(phone_number=phone_clean).exists():
            return f"Row {row_number}: Phone number already exists."
    elif kind == "employee":
        if Employee.objects.filter(phone_number=phone_clean).exists():
            return f"Row {row_number}: Phone number already exists."

    return None


def validate_contact_person_name(
    contact_person_name: str, row_number: int
) -> Tuple[Optional[str], Optional[str], Optional[str]]:

    contact_person_name = str(contact_person_name).strip()
    if not contact_person_name:
        return None, None, f"Row {row_number}: Contact Person Name is required."

    name_without_prefix = re.sub(
        r"^(Mr\.|Mrs\.|Ms\.|Dr\.)\s*", "", contact_person_name, flags=re.IGNORECASE
    ).strip()
    name_parts = name_without_prefix.split(maxsplit=1)
    if not name_parts:
        return None, None, f"Row {row_number}: Invalid Contact Person Name format."

    first_name = name_parts[0]
    last_name = name_parts[1] if len(name_parts) > 1 else ""

    if not first_name.replace(" ", "").isalpha():
        return None, None, f"Row {row_number}: First name must contain only alphabets."
    if last_name and not last_name.replace(" ", "").isalpha():
        return None, None, f"Row {row_number}: Last name must contain only alphabets."

    return first_name, last_name, None


def validate_date_format(date_str: str) -> bool:

    if not date_str or not isinstance(date_str, str):
        return False

    try:
        datetime.strptime(date_str, "%d-%m-%Y")
        return True

    except ValueError:
        return False


def validate_date_range(issuance_date: str, expiry_date: str) -> bool:

    if not validate_date_format(issuance_date) or not validate_date_format(expiry_date):
        return False

    try:
        issuance_dt = datetime.strptime(issuance_date, "%d-%m-%Y")
        expiry_dt = datetime.strptime(expiry_date, "%d-%m-%Y")
        return issuance_dt < expiry_dt
    except ValueError:
        return False


def _validate_media_value(value, allowed_exts):
    """
    Validates that the provided value (URL or path-like string) has an allowed extension.
    Returns a normalized string or None if empty/NaN.
    Raises ValidationError if the extension is not allowed.
    """
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s.lower() == "nan":
        return None
    # Remove querystring before checking extension
    base = s.split("?", 1)[0]
    ext = os.path.splitext(base)[1].lower()
    if ext not in allowed_exts:
        raise ValidationError(
            f"Invalid file type '{ext}'. Allowed: {', '.join(allowed_exts)}"
        )
    return s
