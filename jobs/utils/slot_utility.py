import os
from datetime import date, datetime, time, timedelta

from celery import shared_task
from django.db.models import Q
from dotenv import load_dotenv

from jobs.models import SegregationType, Slot

load_dotenv(override=True)

NO_OF_SLOT_DAYS = int(os.getenv("NO_OF_SLOT_DAYS"))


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
            matching_employees = Employee.objects.filter(skills__in=segregation_type.skills.all()).distinct()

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

                    slot = Slot.objects.create(
                        segregation_type=segregation_type,
                        start_time=current_time.time(),
                        end_time=slot_end_time,
                        date=current_date,
                    )

                    slot.employees.set(matching_employees)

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

                slot = Slot.objects.create(
                    segregation_type=segregation_type,
                    start_time=current_time.time(),
                    end_time=slot_end_time,
                    date=target_date,
                )

                slot.employees.set(matching_employees)

                slots_created.append(slot)
                current_time += slot_duration

        print(f"Created {len(slots_created)} slots for the date: {target_date}")
    except Exception as e:
        print(f"An error occurred while creating slots for the next month. {str(e)}")
