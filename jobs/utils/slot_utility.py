import os
from datetime import date, datetime, time, timedelta
from itertools import combinations

from celery import shared_task
from django.db.models import Q
from dotenv import load_dotenv

from jobs.models import SegregationType, Slot
from jobs.utils import get_shift_for_employee_on_date

load_dotenv(override=True)

NO_OF_SLOT_DAYS = int(os.getenv("NO_OF_SLOT_DAYS"))


def is_within_shift(employee, slot_start, slot_end, slot_date):
    """
    Check if the slot time falls within the employee's shift.
    """
    shift_timings = get_shift_for_employee_on_date(given_date=slot_date, employee=employee, only_shift=True)
    
    for shift in shift_timings:
        shift_start_str, shift_end_str = shift.split(" - ")
        shift_start = datetime.strptime(shift_start_str, "%H:%M").time()
        shift_end = datetime.strptime(shift_end_str, "%H:%M").time()
        
        if shift_start <= slot_start and slot_end <= shift_end:
            return True
    return False

def create_slots():
    from users.models import Employee
    try:
        segregation_types = SegregationType.objects.all()

        if not segregation_types.exists():
            print("No SegregationType instances found.")
            return None

        slots_created = []
        today_date = date.today()
        end_date = today_date + timedelta(days=NO_OF_SLOT_DAYS)

        for segregation_type in segregation_types:
            matching_employees = Employee.objects.filter(
                skills__in=segregation_type.skills.all(),
                is_active=True
            ).distinct()

            if not matching_employees.exists():
                print(f"No employees found with matching skills for SegregationType: {segregation_type.name}")
                continue

            slot_duration = timedelta(minutes=15)
            start_time = time(0, 0)
            end_time = time(23, 45)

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

                    valid_employees = [emp for emp in matching_employees if is_within_shift(emp, current_time.time(), slot_end_time, current_date)]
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
            matching_employees = Employee.objects.filter(skills__in=segregation_type.skills.all()).distinct()

            if not matching_employees.exists():
                print(f"No employees found with matching skills for SegregationType: {segregation_type.name}")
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

                valid_employees = [emp for emp in matching_employees if is_within_shift(emp, current_time.time(), slot_end_time, target_date)]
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
            end_time__lte=end_time_only
        )

        if end_time_only != datetime.min.time():
            slots = slots.exclude(end_time=datetime.min.time())

    else:
        slots = Slot.objects.filter(
            base_filter,
            Q(date=start_date, start_time__gte=start_time_only) |
            Q(date__gt=start_date, date__lt=end_date) |
            Q(date=end_date, end_time__lte=end_time_only)
        )

        if end_time_only == datetime.min.time() or start_time_only > end_time_only:
            slots = slots.filter(
                ~Q(end_time=datetime.min.time())
            )
    
    return slots


def check_slots_availability(segregation_type_id, start_time, no_of_hours, no_of_employees):
    slots = get_slots_within_range(segregation_type_id, start_time, no_of_hours)
    
    if not slots.exists():
        return False
    
    first_slot = slots.first()
    first_slot_employees = list(first_slot.employees.filter(is_active=True).values_list("id", flat=True))
    
    if len(first_slot_employees) < int(no_of_employees):
        return False
    
    employee_combinations = list(combinations(first_slot_employees, int(no_of_employees)))
    
    for combination in employee_combinations:
        combination_set = set(combination)
        
        if all(combination_set.issubset(set(slot.employees.filter(is_active=True).values_list("id", flat=True))) for slot in slots):
            return True
    
    return False
