import os
from datetime import date, datetime, time, timedelta
from itertools import combinations
from django.db.models import Count

from celery import shared_task
from django.db.models import Q
from dotenv import load_dotenv

from jobs.models import SegregationType, Slot
from jobs.utils import get_shift_for_employee_on_date
from dateutil.relativedelta import relativedelta
from collections import deque

load_dotenv(override=True)

NO_OF_SLOT_DAYS = int(os.getenv("NO_OF_SLOT_DAYS"))


def is_within_shift(employee, slot_start, slot_end, slot_date):
    """
    Check if the slot time falls within the employee's shift.
    """
    shift_timings = get_shift_for_employee_on_date(
        given_date=slot_date, employee=employee, only_shift=True
    )
    print("Shift Timing for Employee", employee.first_name, slot_date)

    for shift in shift_timings:
        shift_start_str, shift_end_str = shift.split(" - ")
        shift_start = datetime.strptime(shift_start_str, "%H:%M").time()
        shift_end = datetime.strptime(shift_end_str, "%H:%M").time()

        if shift_start <= slot_start and slot_end <= shift_end:
            return True
    return False


def calculate_end_time(number_of_hours):
    # Starting from midnight
    midnight = datetime.combine(datetime.today(), datetime.min.time())

    # Adding the specified number of hours
    end_time = midnight + timedelta(hours=int(number_of_hours))

    # Subtracting 15 minutes
    end_time_with_deduction = end_time - timedelta(minutes=15)

    # Formatting the end time in 24-hour format (HH:MM:SS)
    return end_time_with_deduction.strftime("%H:%M:%S")


def create_slots():
    from users.models import Employee

    try:
        segregation_types = SegregationType.objects.all()

        if not segregation_types.exists():
            print("No SegregationType instances found.")
            return None

        slots_created = []
        today_date = date(2025, 2, 25)
        end_date = today_date + timedelta(days=NO_OF_SLOT_DAYS)

        for segregation_type in segregation_types:
            matching_employees = Employee.objects.filter(
                skills__in=segregation_type.skills.all(), is_active=True
            ).distinct()

            if not matching_employees.exists():
                print(
                    f"No employees found with matching skills for SegregationType: {segregation_type.name}"
                )
                continue

            slot_duration = timedelta(minutes=15)
            start_time = time(0, 0)
            end_time = time(23, 45)
            print(f"Creating slot for segregation_type {segregation_type}")

            current_date = today_date
            while current_date <= end_date:
                current_time = datetime.combine(current_date, start_time)
                end_of_day = datetime.combine(current_date, end_time)

                while current_time <= end_of_day:
                    slot_end_time = (current_time + slot_duration).time()

                    slot, created = Slot.objects.get_or_create(
                        segregation_type=segregation_type,
                        start_time=current_time.time(),
                        end_time=slot_end_time,
                        date=current_date,
                    )
                    valid_employees = []
                    try:

                        valid_employees = [
                            emp
                            for emp in matching_employees
                            if is_within_shift(
                                emp, current_time.time(), slot_end_time, current_date
                            )
                        ]
                    except Exception as e:
                        print(
                            f"here stuck in loop {e},",
                            current_time.time(),
                            slot_end_time,
                            current_date,
                        )

                    slot.employees.set(valid_employees)

                    slots_created.append(slot)
                    current_time += slot_duration

                current_date += timedelta(days=1)

        print(f"Created {len(slots_created)} slots for the next month.")
    except Exception as e:
        print(f"An error occurred while creating slots for the next month. {str(e)}")


@shared_task
def create_slots_for_one_day():
    from users.models import Employee

    try:
        segregation_types = SegregationType.objects.all()

        if not segregation_types.exists():
            print("No SegregationType instances found.")
            return None

        slots_created = []
        target_date = date.today() + timedelta(days=NO_OF_SLOT_DAYS + 1)

        for segregation_type in segregation_types:
            matching_employees = Employee.objects.filter(
                skills__in=segregation_type.skills.all()
            ).distinct()

            if not matching_employees.exists():
                print(
                    f"No employees found with matching skills for SegregationType: {segregation_type.name}"
                )
                continue

            slot_duration = timedelta(minutes=15)
            start_time = time(0, 0)
            end_time = time(23, 45)

            current_time = datetime.combine(target_date, start_time)
            end_of_day = datetime.combine(target_date, end_time)

            while current_time <= end_of_day:
                slot_end_time = (current_time + slot_duration).time()

                slot, created = Slot.objects.get_or_create(
                    segregation_type=segregation_type,
                    start_time=current_time.time(),
                    end_time=slot_end_time,
                    date=target_date,
                )

                valid_employees = [
                    emp
                    for emp in matching_employees
                    if is_within_shift(
                        emp, current_time.time(), slot_end_time, target_date
                    )
                ]
                slot.employees.set(valid_employees)

                slots_created.append(slot)
                current_time += slot_duration

        print(f"Created {len(slots_created)} slots for the date: {target_date}")
    except Exception as e:
        print(f"An error occurred while creating slots for the next month. {str(e)}")


def get_slots_within_range(segregation_type_id, start_time, no_of_hours):
    end_time = start_time + timedelta(hours=int(no_of_hours))

    start_date, start_time_only = start_time.date(), start_time.time()
    end_date, end_time_only = end_time.date(), end_time.time()

    base_filter = Q(segregation_type_id=segregation_type_id)

    if start_date == end_date:
        slots = Slot.objects.filter(
            base_filter,
            date=start_date,
            start_time__gte=start_time_only,
            end_time__lte=end_time_only,
        )

        if end_time_only != datetime.min.time():
            slots = slots.exclude(end_time=datetime.min.time())

    else:
        slots = Slot.objects.filter(
            base_filter,
            Q(date=start_date, start_time__gte=start_time_only)
            | Q(date__gt=start_date, date__lt=end_date)
            | Q(date=end_date, end_time__lte=end_time_only),
        )

        if end_time_only == datetime.min.time() or start_time_only > end_time_only:
            slots = slots.filter(~Q(end_time=datetime.min.time()))

    return slots


def check_slots_availability(
    segregation_type_id, start_time, no_of_hours, no_of_employees
):

    slots = get_slots_within_range(segregation_type_id, start_time, no_of_hours)

    if not slots.exists():
        return False

    first_slot = slots.first()
    first_slot_employees = list(
        first_slot.employees.filter(is_active=True).values_list("id", flat=True)
    )

    if len(first_slot_employees) < int(no_of_employees):
        return False

    employee_combinations = list(
        combinations(first_slot_employees, int(no_of_employees))
    )

    for combination in employee_combinations:
        combination_set = set(combination)

        if all(
            combination_set.issubset(
                set(slot.employees.filter(is_active=True).values_list("id", flat=True))
            )
            for slot in slots
        ):
            return True

    return False


def get_all_available_slots_with_spillage_against_date(
    date, no_of_hours, no_of_employees, segregation_type
):
    slots = []
    slots_with_employees_current_date = (
        Slot.objects.filter(date=date, segregation_type=segregation_type)
        .annotate(employee_count=Count("employees"))
        .filter(employee_count__gte=no_of_employees)
    )
    date_obj = datetime.strptime(date, "%Y-%m-%d")
    spillage_date = date_obj + relativedelta(days=1)

    end_time = calculate_end_time(no_of_hours)
    slots_with_employees_spillage = (
        Slot.objects.filter(date=spillage_date, segregation_type=segregation_type)
        .annotate(employee_count=Count("employees"))
        .filter(employee_count__gte=no_of_employees)
        .filter(end_time__lte=end_time)  # Adding the condition for end_time
        .exclude(end_time="00:00:00")
    )

    print(slots_with_employees_current_date)
    combined_slots = list(slots_with_employees_current_date) + list(
        slots_with_employees_spillage
    )
    valid_ranges = find_valid_time_ranges(combined_slots, no_of_hours, no_of_employees)
    print("here are the valid ranges", valid_ranges)

    return valid_ranges


def find_valid_time_ranges(time_slots, required_hours, required_employee_count):

    # Convert hours to minutes
    required_minutes = int(required_hours) * 60

    # Convert time slots to a structured list
    structured_slots = []
    for slot in time_slots:
        base_date = slot.date
        start_time = datetime.combine(base_date, slot.start_time)
        end_time = datetime.combine(base_date, slot.end_time)
        employee_set = frozenset(emp.id for emp in slot.employees.all())
        structured_slots.append((start_time, end_time, employee_set))

    # Sort by start time
    structured_slots.sort(key=lambda x: x[0])

    # Sliding window approach
    window = deque()
    total_minutes = 0
    valid_ranges = []

    for start_time, end_time, employee_set in structured_slots:
        # Remove outdated slots from the window
        while (
            window
            and (start_time - window[0][0]).total_seconds() / 60 >= required_minutes
        ):
            old_start, old_end, old_employees = window.popleft()
            total_minutes -= (old_end - old_start).total_seconds() / 60

        # Add new slot if employee count matches
        if len(employee_set) >= int(required_employee_count):
            window.append((start_time, end_time, employee_set))
            total_minutes += (end_time - start_time).total_seconds() / 60

            # Check if total duration meets required time
            if total_minutes >= required_minutes:
                valid_ranges.append((window[0][0], window[-1][1]))

    return valid_ranges
