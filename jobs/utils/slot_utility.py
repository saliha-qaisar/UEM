import os
from collections import deque
from datetime import date, datetime, time, timedelta
from django.core.cache import cache

from celery import shared_task
from dateutil.relativedelta import relativedelta
from django.db.models import Prefetch, Q, Sum
from django.db import transaction
from dotenv import load_dotenv

from jobs.enums import JobStatus
from jobs.models import Job, SegregationType, Slot, SlotEmployee
from jobs.models.job import JobEmployee
from jobs.utils import (
    filter_jobs_by_segregation_type_and_employees,
    get_shift_for_employee_on_date,
)
from jobs.utils.job_utility import get_job_hours
from jobs.utils.segregation_utility import get_segregation_type_or_404
from users.enums import UserTypes
from users.utils import check_holiday, get_employee_or_service_provider

load_dotenv(override=True)

NO_OF_SLOT_DAYS = int(os.getenv("NO_OF_SLOT_DAYS", 7))


def is_within_shift(employee, slot_start, slot_end, slot_date):
    """
    Check if the slot time falls within the employee's shift.
    """
    shift_timings = get_shift_for_employee_on_date(
        given_date=slot_date, employee=employee, only_shift=True
    )

    for shift in shift_timings:
        shift_start_str, shift_end_str = shift.split(" - ")
        shift_start = datetime.strptime(shift_start_str, "%H:%M").time()
        shift_end = datetime.strptime(shift_end_str, "%H:%M").time()

        if shift_start <= slot_start and slot_end <= shift_end:
            return True
    return False


def calculate_end_time(number_of_hours):

    midnight = datetime.combine(datetime.today(), datetime.min.time())

    end_time = midnight + timedelta(hours=int(number_of_hours))

    end_time_with_deduction = end_time - timedelta(minutes=15)

    return end_time_with_deduction.strftime("%H:%M:%S")


def get_upcoming_jobs_of_employee(employee):

    jobs = Job.objects.filter(
        employees=employee,
        status__in=[
            JobStatus.EMPLOYEE_ACCEPTED.value,
            JobStatus.ESCALATED_TO_COORDINATOR.value,
        ],
    ).prefetch_related(
        Prefetch(
            "jobemployee_set",
            queryset=JobEmployee.objects.select_related("employee"),
            to_attr="assigned_employees",
        )
    )

    return jobs


@shared_task(queue="default", routing_key="task.create_slots")
def create_slots(segregration_type_ids=None):
    from users.models import Employee, ServiceProvider

    try:
        segregation_types = None

        if segregration_type_ids and segregration_type_ids != []:

            segregation_types = SegregationType.objects.filter(
                id__in=segregration_type_ids, is_active=True
            )
        else:
            segregation_types = SegregationType.objects.all().filter(is_active=True)

        if not segregation_types.exists():
            print("No SegregationType instances found")
            return None

        processing_ids = cache.get("slots_processing_ids") or set()
        pending_ids = [
            type.id for type in segregation_types if type.id not in processing_ids
        ]

        if not pending_ids:
            print(
                f"Slots creation for all requested segregation types is already in process — skipping."
            )
            return None

        new_processing_ids = processing_ids.union(pending_ids)
        cache.set("slots_processing_ids", new_processing_ids, timeout=300)

        segregation_types_to_process = segregation_types.filter(id__in=pending_ids)
        slots_created = []
        today_date = date.today()
        end_date = today_date + timedelta(days=NO_OF_SLOT_DAYS)

        for segregation_type in segregation_types_to_process:
            matching_employees = Employee.objects.filter(
                skills__in=segregation_type.skills.all(), is_active=True
            ).distinct()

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
                    print(
                        f"Created Slot for segregation_type {segregation_type.name}: {current_date}:{current_time.time()} - {slot_end_time} "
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
                        pass

                    for employee in valid_employees:
                        print(f"Valid Employees of slot {employee.first_name} ")
                        job_count = 1
                        if employee._get_user_type() == UserTypes.SERVICE_PROVIDER:
                            job_count = ServiceProvider.objects.get(
                                id=employee.id
                            ).workload_limit
                        SlotEmployee.objects.update_or_create(
                            slot=slot,
                            employee=employee,
                            defaults={"job_count": job_count},
                        )

                    slots_created.append(slot)
                    current_time += slot_duration

                current_date += timedelta(days=1)

        print(f"Created {len(slots_created)} slots for the next month.")
    except Exception as e:
        print(f"An error occurred while creating slots for the next month. {str(e)}")


@shared_task(queue="nightly", routing_key="nightly.create_slots_for_one_day")
def create_slots_for_one_day(slot_creation_date=None):
    from users.models import Employee, ServiceProvider

    try:
        print(f"Starting creating slots for {NO_OF_SLOT_DAYS} days.")
        segregation_types = SegregationType.objects.all().filter(is_active=True)

        if not segregation_types.exists():
            print("No SegregationType instances found.")
            return None

        slots_created = []
        target_date = slot_creation_date
        segregation_summary = {}
        if not slot_creation_date:
            target_date = date.today() + timedelta(days=NO_OF_SLOT_DAYS + 1)

        for segregation_type in segregation_types:
            matching_employees = Employee.objects.filter(
                skills__in=segregation_type.skills.all(), is_active=True
            ).distinct()

            slot_duration = timedelta(minutes=15)
            start_time = time(0, 0)
            end_time = time(23, 45)

            current_time = datetime.combine(target_date, start_time)
            end_of_day = datetime.combine(target_date, end_time)

            total_slots_for_segregation = 0
            valid_employee_map = {}

            while current_time <= end_of_day:
                slot_end_time = (current_time + slot_duration).time()

                slot, created = Slot.objects.get_or_create(
                    segregation_type=segregation_type,
                    start_time=current_time.time(),
                    end_time=slot_end_time,
                    date=target_date,
                )
                if created:
                    print(
                        f"Created Slot for segregation_type {segregation_type.name}: {target_date}:{current_time.time()} - {slot_end_time} "
                    )

                valid_employees = []
                try:

                    valid_employees = [
                        emp
                        for emp in matching_employees
                        if is_within_shift(
                            emp, current_time.time(), slot_end_time, target_date
                        )
                    ]
                except Exception as e:
                    print(f"    ⚠ Error in is_within_shift: {e}")
                    valid_employees = []

                for employee in valid_employees:
                    job_count = 1
                    if employee._get_user_type() == UserTypes.SERVICE_PROVIDER:
                        job_count = ServiceProvider.objects.get(
                            id=employee.id
                        ).workload_limit
                    SlotEmployee.objects.update_or_create(
                        slot=slot,
                        employee=employee,
                        defaults={"job_count": job_count},
                    )
                valid_employee_map[f"{current_time.time()}-{slot_end_time}"] = [
                    emp.id for emp in valid_employees
                ]
                slots_created.append(slot)
                total_slots_for_segregation += 1
                current_time += slot_duration
            segregation_summary[segregation_type.name] = {
                "total_slots": total_slots_for_segregation,
                "matching_employees": list(
                    matching_employees.values_list("id", flat=True)
                ),
                "slots_with_valid_employees": valid_employee_map,
            }
        print("\n=== Summary ===")
        for seg, details in segregation_summary.items():
            print(f"Segregation: {seg}")
            print(f"  Total Slots: {details['total_slots']}")
            print(f"  Matching Employees: {details['matching_employees']}")
            print(
                f"  Slots with valid employees: {details['slots_with_valid_employees']}"
            )

        print(f"\nCreated {len(slots_created)} slots total for the date: {target_date}")

        return {
            "status": "success",
            "slots_created": len(slots_created),
            "segregation_summary": segregation_summary,
        }

    except Exception as e:
        print(f"An error occurred while creating slots for the next month. {str(e)}")


def get_slots_within_range(segregation_type_id, start_time, no_of_hours):
    end_time = start_time + timedelta(hours=int(no_of_hours))

    start_date, start_time_only = start_time.date(), start_time.time()
    end_date, end_time_only = end_time.date(), end_time.time()

    base_filter = Q(segregation_type_id=segregation_type_id)

    if end_time_only == datetime.min.time():
        end_date = start_date

    if start_date == end_date and end_time_only == datetime.min.time():
        slots = Slot.objects.filter(
            base_filter,
            date=start_date,
            start_time__gte=start_time_only,
        ).prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )
    elif start_date == end_date:
        slots = Slot.objects.filter(
            base_filter,
            date=start_date,
            start_time__gte=start_time_only,
            end_time__lte=end_time_only,
        ).prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )

        slots = slots.exclude(end_time=datetime.min.time())
    else:
        slots = Slot.objects.filter(
            base_filter,
            Q(date=start_date, start_time__gte=start_time_only)
            | Q(date__gt=start_date, date__lt=end_date)
            | Q(date=end_date, end_time__lte=end_time_only),
        ).prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )
        slots = slots.filter(~Q(date=end_date, end_time=datetime.min.time()))

    return slots


def get_slots_within_range_for_buffer(segregation_type_id, start_time, end_time):

    start_date, start_time_only = start_time.date(), start_time.time()
    end_date, end_time_only = end_time.date(), end_time.time()

    base_filter = Q(segregation_type_id=segregation_type_id)

    if end_time_only == datetime.min.time():
        end_date = start_date

    if start_date == end_date and end_time_only == datetime.min.time():
        slots = Slot.objects.filter(
            base_filter,
            date=start_date,
            start_time__gte=start_time_only,
        ).prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )
    elif start_date == end_date:
        slots = Slot.objects.filter(
            base_filter,
            date=start_date,
            start_time__gte=start_time_only,
            end_time__lte=end_time_only,
        ).prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )

        slots = slots.exclude(end_time=datetime.min.time())
    else:
        slots = Slot.objects.filter(
            base_filter,
            Q(date=start_date, start_time__gte=start_time_only)
            | Q(date__gt=start_date, date__lt=end_date)
            | Q(date=end_date, end_time__lte=end_time_only),
        ).prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )
        slots = slots.filter(~Q(date=end_date, end_time=datetime.min.time()))

    return slots


def check_slots_availability(
    segregation_type_id,
    start_time,
    no_of_hours,
    no_of_employees,
    with_employees=False,
    employees=None,
):
    if check_holiday(start_time.date()):
        return False

    slots = get_slots_within_range(segregation_type_id, start_time, no_of_hours)

    if not slots.exists():
        return False

    slot_employees_list = [
        {
            se.employee.id: se.job_count
            for se in slot.slot_employees
            if se.employee.is_active
            and se.employee._get_user_type() == UserTypes.EMPLOYEE.value
        }
        for slot in slots
    ]
    slot_service_provider_list = [
        {
            se.employee.id: se.job_count
            for se in slot.slot_employees
            if se.employee.is_active
            and se.employee._get_user_type() == UserTypes.SERVICE_PROVIDER.value
        }
        for slot in slots
    ]

    common_emp_keys = set(slot_employees_list[0].keys())
    for slot in slot_employees_list[1:]:
        common_emp_keys.intersection_update(slot.keys())

    min_emp_counts = {
        key: min(slot[key] for slot in slot_employees_list if key in slot)
        for key in common_emp_keys
    }

    common_sp_keys = set(slot_service_provider_list[0].keys())
    for slot in slot_service_provider_list[1:]:
        common_sp_keys.intersection_update(slot.keys())

    min_sp_counts = {
        key: min(slot[key] for slot in slot_service_provider_list if key in slot)
        for key in common_sp_keys
    }

    total_employee_jobs = sum(min_emp_counts.values())
    total_sp_jobs = sum(min_sp_counts.values())
    if not with_employees:

        if total_employee_jobs >= int(no_of_employees) or total_sp_jobs >= int(
            no_of_employees
        ):
            return True
    else:
        is_valid = True

        for key, required_count in employees.items():

            if (key in min_emp_counts and min_emp_counts[key] >= required_count) or (
                key in min_sp_counts and min_sp_counts[key] >= required_count
            ):
                continue

            else:
                is_valid = False
                break
        return is_valid

    return False


def get_all_available_slots_with_spillage_against_date(
    date, no_of_hours, no_of_employees, segregation_type, job=None, assignment=False
):

    slots = []
    slots_with_employees_current_date = (
        Slot.objects.filter(date=date, segregation_type=segregation_type)
        .annotate(employee_count=Sum("slotemployee__job_count"))
        .filter(employee_count__gte=no_of_employees)
        .prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )
    )
    date_obj = datetime.strptime(date, "%Y-%m-%d")
    spillage_date = date_obj + relativedelta(days=1)

    end_time = calculate_end_time(no_of_hours)
    slots_with_employees_spillage = (
        Slot.objects.filter(date=spillage_date, segregation_type=segregation_type)
        .annotate(employee_count=Sum("slotemployee__job_count"))
        .filter(employee_count__gte=no_of_employees)
        .filter(end_time__lte=end_time)
        .exclude(end_time="00:00:00")
        .prefetch_related(
            Prefetch(
                "slotemployee_set",
                queryset=SlotEmployee.objects.all(),
                to_attr="slot_employees",
            )
        )
    )

    combined_slots = list(slots_with_employees_current_date) + list(
        slots_with_employees_spillage
    )

    valid_ranges = find_valid_time_ranges(combined_slots, no_of_hours, no_of_employees)

    valid_time_ranges = filter_future_slots(slots=valid_ranges)

    if job and assignment == False:
        filtered_slots_by_employees = {}
        employees = job.job_employees
        for emp in employees:
            filtered_slots_by_employees[emp.employee.id] = emp.count
        jobs_filtered_slots = filter_slots_by_employees(
            valid_time_ranges, filtered_slots_by_employees
        )
        return jobs_filtered_slots

    if job and assignment == True:
        job_start_time = job.booking.start_time
        job_date = job.booking.date
        start_datetime = datetime.combine(job_date, job_start_time)
        job_duration = timedelta(hours=int(get_job_hours(job)))
        job_end_datetime = start_datetime + job_duration

        job_start = start_datetime.time()
        job_end = job_end_datetime.time()

        for slot in valid_time_ranges:
            slot_start = (
                slot["start_time"].time()
                if isinstance(slot["start_time"], datetime)
                else datetime.fromisoformat(slot["start_time"]).time()
            )
            slot_end = (
                slot["end_time"].time()
                if isinstance(slot["end_time"], datetime)
                else datetime.fromisoformat(slot["end_time"]).time()
            )

            if slot_start == job_start and slot_end == job_end:
                return [slot]
        return []

    return valid_time_ranges


def find_valid_time_ranges(time_slots, required_hours, required_employee_count):

    required_minutes = int(required_hours) * 60

    structured_slots = []
    for slot in time_slots:
        base_date = slot.date
        start_time = datetime.combine(base_date, slot.start_time)
        end_time = datetime.combine(base_date, slot.end_time)
        if end_time < start_time:
            end_time += timedelta(days=1)
        employee_job_counts = {
            emp.employee.id: emp.job_count
            for emp in slot.slot_employees
            if emp.employee._get_user_type() == UserTypes.EMPLOYEE.value
        }
        service_provider_job_counts = {
            emp.employee.id: emp.job_count
            for emp in slot.slot_employees
            if emp.employee._get_user_type() == UserTypes.SERVICE_PROVIDER.value
        }
        structured_slots.append(
            (start_time, end_time, employee_job_counts, service_provider_job_counts)
        )

    structured_slots.sort(key=lambda x: x[0])

    window = deque()

    total_minutes = 0
    valid_ranges = []

    for (
        start_time,
        end_time,
        employee_job_counts,
        service_provider_job_counts,
    ) in structured_slots:

        while window:

            earliest_start, earliest_end, _, _ = window[0]
            elapsed_time = (start_time - earliest_start).total_seconds() / 60

            if elapsed_time >= required_minutes:
                window.popleft()
                total_minutes -= (earliest_end - earliest_start).total_seconds() / 60
            else:
                break

        cumulative_job_count_employee = sum(employee_job_counts.values())
        cumulative_job_count_servicd_provider = sum(
            service_provider_job_counts.values()
        )

        if cumulative_job_count_employee >= int(
            required_employee_count
        ) or cumulative_job_count_servicd_provider >= int(required_employee_count):
            window.append(
                (start_time, end_time, employee_job_counts, service_provider_job_counts)
            )
            total_minutes += (end_time - start_time).total_seconds() / 60

        if total_minutes >= required_minutes:
            all_employees = {}
            all_service_providers = {}

            common_employees = set(window[0][2].keys())
            common_service_providers = set(window[0][3].keys())

            for _, _, job_counts, sp_job_counts in window:
                common_employees &= set(job_counts.keys())
                common_service_providers &= set(sp_job_counts.keys())

            for _, _, job_counts, sp_job_counts in window:
                for emp_id in common_employees:
                    all_employees[emp_id] = min(
                        all_employees.get(emp_id, float("inf")),
                        job_counts.get(emp_id, 0),
                    )

                for sp_id in common_service_providers:
                    all_service_providers[sp_id] = min(
                        all_service_providers.get(sp_id, float("inf")),
                        sp_job_counts.get(sp_id, 0),
                    )

            total_valid_employee_count = sum(all_employees.values())
            total_valid_service_provider_count = sum(all_service_providers.values())

            if total_valid_employee_count >= int(
                required_employee_count
            ) or total_valid_service_provider_count >= int(required_employee_count):
                valid_ranges.append(
                    {
                        "start_time": window[0][0],
                        "end_time": window[-1][1],
                        "employees": all_employees,
                        "serviceproviders": all_service_providers,
                    }
                )

    return valid_ranges


def filter_future_slots(slots):
    current_datetime = datetime.now() + timedelta(minutes=30)
    future_slots = []
    for slot in slots:
        start_datetime = slot["start_time"]

        if start_datetime > current_datetime:
            future_slots.append(slot)

    return future_slots


def filter_slots_by_employees(slots, filter_param):
    filtered_slots = []

    for slot in slots:
        is_valid = True

        for key, required_count in filter_param.items():

            if (
                key in slot["employees"] and slot["employees"][key] >= required_count
            ) or (
                key in slot["serviceproviders"]
                and slot["serviceproviders"][key] >= required_count
            ):
                continue
            else:
                is_valid = False
                break

        if is_valid:
            filtered_slots.append(slot)

    return filtered_slots


def get_selected_slots_with_employees(segregation_type_id, start_time, no_of_hours):
    slots = get_slots_within_range(segregation_type_id, start_time, no_of_hours)

    if not slots.exists():
        return None

    # Get the start time from the first slot and end time from the last slot
    start_time = slots.first().start_time
    end_time = slots.last().end_time

    slot_employees_list = [
        {
            se.employee.id: se.job_count
            for se in slot.slot_employees
            if se.employee.is_active
            and se.employee._get_user_type() == UserTypes.EMPLOYEE.value
        }
        for slot in slots
    ]
    slot_service_provider_list = [
        {
            se.employee.id: se.job_count
            for se in slot.slot_employees
            if se.employee.is_active
            and se.employee._get_user_type() == UserTypes.SERVICE_PROVIDER.value
        }
        for slot in slots
    ]
    common_emp_keys = set(slot_employees_list[0].keys())
    for slot in slot_employees_list[1:]:
        common_emp_keys.intersection_update(slot.keys())

    min_emp_counts = {
        key: min(slot[key] for slot in slot_employees_list if key in slot)
        for key in common_emp_keys
    }

    common_sp_keys = set(slot_service_provider_list[0].keys())
    for slot in slot_service_provider_list[1:]:
        common_sp_keys.intersection_update(slot.keys())

    min_sp_counts = {
        key: min(slot[key] for slot in slot_service_provider_list if key in slot)
        for key in common_sp_keys
    }

    return {
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "employees": min_emp_counts,
        "serviceproviders": min_sp_counts,
    }


def get_seggregations_against_employee(target_emp):

    emp_skills = target_emp.skills.all()
    targeted_segregation_types = (
        SegregationType.objects.filter(skills__in=emp_skills)
        .filter(is_active=True)
        .distinct()
    )
    return targeted_segregation_types


def get_segregations_against_skills(skills_ids):
    if not skills_ids:
        return SegregationType.objects.none()

    targeted_segregation_types = (
        SegregationType.objects.filter(skills__in=skills_ids)
        .filter(is_active=True)
        .distinct()
    )
    return targeted_segregation_types


@shared_task(queue="default", routing_key="task.append_employee_in_associated_slots")
def append_employee_in_associated_slots(user_id, segregation_type=None):
    """
    Optimized version of slot append function with significant performance improvements:
    1. Bulk operations instead of individual creates
    2. Single transaction for all operations
    3. Batch processing to reduce memory usage
    4. Efficient duplicate checking
    5. Reduced database queries
    """
    try:

        target_emp = get_employee_or_service_provider(user_id)

        if segregation_type is None:
            segregation_types = get_seggregations_against_employee(target_emp)
        else:
            segregation_types = (
                [segregation_type]
                if not isinstance(segregation_type, list)
                else segregation_type
            )

        today_date = date.today()
        last_date_of_slots = today_date + timedelta(days=NO_OF_SLOT_DAYS)

        if target_emp.effective_date > last_date_of_slots:
            print(f"Effective date is outside the range for {target_emp.first_name}")
            return

        start_date = max(
            target_emp.effective_date, today_date
        )  # Don't create past slots
        end_date = last_date_of_slots

        with transaction.atomic():
            total_slots_processed = 0

            for segregation_type in segregation_types:
                slots_processed = _process_segregation_type_optimized(
                    target_emp, segregation_type, start_date, end_date
                )
                total_slots_processed += slots_processed

        print(
            f"Processed {total_slots_processed} slots for employee {target_emp.first_name}"
        )

    except Exception as e:
        print(f"Error updating slots for employee {user_id}: {e}")
        raise


def _process_segregation_type_optimized(
    target_emp, segregation_type, start_date, end_date
):
    """
    Process slots for a single segregation type with optimized bulk operations
    """
    BATCH_SIZE = 1000
    slot_duration = timedelta(minutes=15)
    start_time = time(0, 0)
    end_time = time(23, 45)

    job_count = (
        target_emp.workload_limit
        if target_emp._get_user_type() == UserTypes.SERVICE_PROVIDER
        else 1
    )

    slots_to_create = []
    existing_slots_for_employee = []
    slots_processed = 0

    current_date = start_date
    while current_date <= end_date:

        existing_slots = set(
            Slot.objects.filter(
                segregation_type=segregation_type, date=current_date
            ).values_list("start_time", "end_time", flat=False)
        )

        current_time = datetime.combine(current_date, start_time)
        end_of_day = datetime.combine(current_date, end_time)

        while current_time <= end_of_day:
            slot_end_time = (current_time + slot_duration).time()
            slot_key = (current_time.time(), slot_end_time)

            if _is_employee_available(
                target_emp, current_time.time(), slot_end_time, current_date
            ):
                if slot_key not in existing_slots:
                    # Slot doesn't exist - create new slot
                    slot_data = {
                        "segregation_type": segregation_type,
                        "start_time": current_time.time(),
                        "end_time": slot_end_time,
                        "date": current_date,
                    }
                    slots_to_create.append(slot_data)
                else:
                    existing_slots_for_employee.append(
                        {
                            "segregation_type": segregation_type,
                            "start_time": current_time.time(),
                            "end_time": slot_end_time,
                            "date": current_date,
                        }
                    )

            current_time += slot_duration

            if len(slots_to_create) >= BATCH_SIZE:
                slots_processed += _bulk_create_slots_and_employees(
                    slots_to_create, target_emp, job_count
                )
                slots_to_create = []
            if len(existing_slots_for_employee) >= BATCH_SIZE:
                slots_processed += _bulk_create_slot_employees_for_existing_slots(
                    existing_slots_for_employee, target_emp, job_count
                )
                existing_slots_for_employee = []

        current_date += timedelta(days=1)

    # Process remaining slots
    if slots_to_create:
        slots_processed += _bulk_create_slots_and_employees(
            slots_to_create, target_emp, job_count
        )
    if existing_slots_for_employee:
        slots_processed += _bulk_create_slot_employees_for_existing_slots(
            existing_slots_for_employee, target_emp, job_count
        )

    return slots_processed


def process_dates_in_batches(
    dates_batch, segregation_type, no_of_hours, no_of_employees, job
):

    batch_results = {}

    for current_date in dates_batch:
        date_str = str(current_date)

        if check_holiday(current_date):
            batch_results[date_str] = []
            continue

        available_slots = get_all_available_slots_with_spillage_against_date(
            date_str, no_of_hours, no_of_employees, segregation_type, job
        )
        batch_results[date_str] = available_slots

    return batch_results


def _bulk_create_slot_employees_for_existing_slots(slots_data, target_emp, job_count):
    """
    Create SlotEmployee relationships for existing slots where the relationship doesn't exist
    """
    if not slots_data:
        return 0

    slot_criteria = []
    for slot_data in slots_data:
        slot_criteria.append(
            Q(
                segregation_type=slot_data["segregation_type"],
                start_time=slot_data["start_time"],
                end_time=slot_data["end_time"],
                date=slot_data["date"],
            )
        )

    combined_criteria = slot_criteria[0]
    for criteria in slot_criteria[1:]:
        combined_criteria |= criteria

    existing_slots = list(Slot.objects.filter(combined_criteria))

    existing_slot_employees = set(
        SlotEmployee.objects.filter(
            slot__in=existing_slots, employee=target_emp
        ).values_list("slot_id", flat=True)
    )

    slot_employee_objects = []
    for slot in existing_slots:
        if slot.id not in existing_slot_employees:
            slot_employee_objects.append(
                SlotEmployee(slot=slot, employee=target_emp, job_count=job_count)
            )

    if slot_employee_objects:
        SlotEmployee.objects.bulk_create(
            slot_employee_objects, ignore_conflicts=True, batch_size=500
        )

    return len(existing_slots)


def _bulk_create_slots_and_employees(slots_data, target_emp, job_count):
    """
    Bulk create slots and slot employees in a single operation
    """
    if not slots_data:
        return 0

    slot_criteria = []
    for slot_data in slots_data:
        slot_criteria.append(
            Q(
                segregation_type=slot_data["segregation_type"],
                start_time=slot_data["start_time"],
                end_time=slot_data["end_time"],
                date=slot_data["date"],
            )
        )

    # Combine all criteria with OR to find existing slots
    combined_criteria = slot_criteria[0]
    for criteria in slot_criteria[1:]:
        combined_criteria |= criteria

    existing_slots = list(Slot.objects.filter(combined_criteria))
    existing_slot_keys = {
        (slot.segregation_type, slot.start_time, slot.end_time, slot.date): slot
        for slot in existing_slots
    }

    new_slots_data = []
    for slot_data in slots_data:
        slot_key = (
            slot_data["segregation_type"],
            slot_data["start_time"],
            slot_data["end_time"],
            slot_data["date"],
        )
        if slot_key not in existing_slot_keys:
            new_slots_data.append(slot_data)

    # Create new slots
    created_slots = []
    if new_slots_data:
        slot_objects = [Slot(**slot_data) for slot_data in new_slots_data]
        created_slots = Slot.objects.bulk_create(slot_objects, batch_size=500)

    all_relevant_slots = existing_slots + created_slots

    existing_slot_employees = set(
        SlotEmployee.objects.filter(
            slot__in=all_relevant_slots, employee=target_emp
        ).values_list("slot_id", flat=True)
    )

    slot_employee_objects = []
    for slot in all_relevant_slots:
        if slot.id not in existing_slot_employees:
            slot_employee_objects.append(
                SlotEmployee(slot=slot, employee=target_emp, job_count=job_count)
            )

    if slot_employee_objects:
        SlotEmployee.objects.bulk_create(
            slot_employee_objects, ignore_conflicts=True, batch_size=500
        )

    return len(all_relevant_slots)


def _is_employee_available(employee, start_time, end_time, date):
    """
    Optimized version of shift checking with caching
    """
    try:
        return is_within_shift(employee, start_time, end_time, date)
    except Exception:
        return False


def pop_out_employee_from_slots(slot, employee):
    try:
        slot_employee = SlotEmployee.objects.filter(slot=slot, employee=employee)
        if slot_employee:
            print(
                "Popped out that slot_employee from slot", slot_employee, slot, employee
            )
            slot_employee.delete()
            return True
        return False
    except Exception as e:
        print(f"Failed to remove employee {employee} from slot {slot}")


def cancel_and_esclate_jobs_to_coordinator(employee, delete_jobs=None):
    try:
        jobs = None
        if delete_jobs == None:
            jobs = get_upcoming_jobs_of_employee(employee)
        else:
            jobs = delete_jobs

        for job in jobs:
            print(f"Removed employee {employee} from job {job}")
            JobEmployee.objects.filter(job=job, employee=employee).first().delete()
            job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
            job.save()
    except Exception as e:
        raise Exception(
            f"An error occurred while trying to cancel jobs from employee{employee}"
        )


def remove_employee_from_slots(employee, segregation_type=None):
    try:
        import traceback

        caller = traceback.extract_stack()[-2].name
        print(f"remove_employee_from_slots() CALLED BY →>> {caller}")

        removed_employee_from_slots = []
        segregation_types = None
        if segregation_type == None:
            segregation_types = get_seggregations_against_employee(employee)
        else:
            segregation_types = segregation_type

        start_date = date.today()
        end_date = start_date + timedelta(days=NO_OF_SLOT_DAYS)
        for segregation_type in segregation_types:
            slot_duration = timedelta(minutes=15)
            start_time = time(0, 0)
            end_time = time(23, 45)
            current_date = start_date
            while current_date <= end_date:
                current_time = datetime.combine(current_date, start_time)
                end_of_day = datetime.combine(current_date, end_time)

                while current_time <= end_of_day:
                    slot_end_time = (current_time + slot_duration).time()
                    print(
                        f"Getting slot for segregation_type {segregation_type} :----- {current_date}: {current_time} - {slot_end_time}----"
                    )

                    slot = Slot.objects.filter(
                        segregation_type=segregation_type,
                        start_time=current_time.time(),
                        end_time=slot_end_time,
                        date=current_date,
                    ).first()
                    if slot:
                        is_removed = pop_out_employee_from_slots(
                            slot=slot, employee=employee
                        )
                        if is_removed:
                            removed_employee_from_slots.append(slot)
                    current_time += slot_duration

                current_date += timedelta(days=1)

        print(f"Updated {len(removed_employee_from_slots)} slots for the next month.")

    except Exception as e:
        raise Exception(
            f"An error occurred while trying to remove employee {employee} from slots {str(e)}"
        )


@shared_task(
    queue="default",
    routing_key="task.update_slots_and_upcoming_jobs_of_offboarded_employees",
)
def update_slots_and_upcoming_jobs_of_offboarded_employees(user_id):
    try:
        employee = get_employee_or_service_provider(user_id)
        remove_employee_from_slots(employee)
        cancel_and_esclate_jobs_to_coordinator(employee=employee)
    except Exception as e:
        print(
            "An error occurred while updating slots and upcoming jobs of offboarded employees",
            e,
        )


@shared_task(
    queue="default", routing_key="task.update_slots_of_employee_according_to_shifts"
)
def update_slots_of_employee_according_to_shifts(emp_id):
    try:
        from jobs.tasks.worker_assignment_task import (
            append_or_add_employee,
            update_or_remove_employee,
        )

        employee = get_employee_or_service_provider(emp_id)
        is_target_employee = employee._get_user_type() != UserTypes.SERVICE_PROVIDER
        remove_employee_from_slots(employee)
        append_employee_in_associated_slots(emp_id)
        jobs = get_upcoming_jobs_of_employee(employee=employee)
        for job in jobs:
            assigned_employees = {}
            filtered_employee = [
                emp for emp in job.assigned_employees if emp.employee.id == emp_id
            ]
            assigned_workload_of_employee = filtered_employee[0].count

            if job.booking.date >= employee.effective_date:
                i = 0

                start_datetime = datetime.combine(
                    job.booking.date, job.booking.start_time
                )
                slots = get_selected_slots_with_employees(
                    segregation_type_id=job.segregation_type.id,
                    start_time=start_datetime,
                    no_of_hours=job.no_of_hours,
                )
                valid_slots = get_slots_within_range(
                    job.segregation_type.id, start_datetime, job.no_of_hours
                )

                check_if_employee_is_in_slot = (
                    employee.id in slots["employees"]
                    if is_target_employee
                    else employee.id in slots["serviceproviders"]
                )
                if check_if_employee_is_in_slot:
                    start_buffer_datetime = datetime.combine(
                        job.booking.date, job.booking.start_time
                    ) + timedelta(hours=job.no_of_hours)
                    end_buffer_datetime = start_buffer_datetime + timedelta(minutes=30)

                    buffer_slots = get_slots_within_range_for_buffer(
                        segregation_type_id=job.segregation_type.id,
                        start_time=start_buffer_datetime,
                        end_time=end_buffer_datetime,
                    )
                    all_slots = valid_slots | buffer_slots

                    print("ALl slots", all_slots)

                    for slot_chunk in all_slots:
                        if is_target_employee:
                            is_employee_added = False
                            if i == 0:
                                append_or_add_employee(job, employee)
                                assigned_employees[employee.id] = 1
                                update_or_remove_employee(slot_chunk, employee)

                        else:
                            emp_id = employee.id
                            assignment = employee.workload_limit
                            if assigned_workload_of_employee <= assignment:
                                assign_count = min(
                                    employee.workload_limit,
                                    assigned_workload_of_employee,
                                )
                            else:
                                job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                                job.save()

                            if i == 0:
                                append_or_add_employee(job, employee, assign_count)
                                assigned_employees[emp_id] = assign_count
                            update_or_remove_employee(
                                slot_chunk, employee, decrement=assign_count
                            )

                    i = i + 1
                else:
                    JobEmployee.objects.filter(
                        job=job, employee=emp_id
                    ).first().delete()
                    job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                    job.save()
    except Exception as e:
        print(
            "An error occurred while updating slots and upcoming jobs of  employees if shifts are changed",
            e,
        )


def get_jobs_of_particular_segregation_and_employee(employee_id, segregation_types):
    target_emp = get_employee_or_service_provider(employee_id)
    jobs = Job.objects.filter(
        employees=target_emp,
        segregation_type__in=segregation_types,
    ).prefetch_related(
        Prefetch(
            "jobemployee_set",
            queryset=JobEmployee.objects.select_related("employee"),
            to_attr="assigned_employees",
        )
    )

    return jobs


def append_employee_in_segregation_based_on_added_skills(skill_ids, employee_id):
    target_emp = get_employee_or_service_provider(employee_id)
    segregation_types = get_segregations_against_skills(skill_ids)
    employee_skill_ids = set(target_emp.skills.values_list("id", flat=True))
    valid_segregations = []
    print("Here are the before segregations", segregation_types)
    for segregation in segregation_types:
        segregation_skill_ids = set(segregation.skills.values_list("id", flat=True))
        common_skills = segregation_skill_ids.intersection(employee_skill_ids) - set(
            skill_ids
        )
        if common_skills:
            print(
                f"Segregation {segregation.id} has common skills: {common_skills}, There for employee is already appended in this segregation"
            )
        elif not common_skills:
            valid_segregations.append(segregation)
    append_employee_in_associated_slots(employee_id, valid_segregations)
    return segregation_types


def delete_employee_in_segregation_based_on_deleted_skills(skill_ids, employee_id):
    target_emp = get_employee_or_service_provider(employee_id)
    segregation_types = get_segregations_against_skills(skill_ids)
    employee_skill_ids = set(target_emp.skills.values_list("id", flat=True))
    valid_segregations = []
    print("Here are the before segregation", segregation_types)
    for segregation in segregation_types:
        segregation_skill_ids = set(segregation.skills.values_list("id", flat=True))
        common_skills = segregation_skill_ids.intersection(employee_skill_ids) - set(
            skill_ids
        )
        if common_skills:
            print(
                f"Segregation {segregation.id} has common skills: {common_skills}, There for employee is still valid for this segregation"
            )
        elif not common_skills:
            valid_segregations.append(segregation)
    remove_employee_from_slots(employee_id, valid_segregations)
    jobs = get_jobs_of_particular_segregation_and_employee(
        employee_id, valid_segregations
    )
    cancel_and_esclate_jobs_to_coordinator(target_emp, jobs)


@shared_task(
    queue="default",
    routing_key="task.append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills",
)
def append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills(
    added_skills, deleted_skills, employee_id
):
    try:
        if added_skills:
            append_employee_in_segregation_based_on_added_skills(
                added_skills, employee_id
            )
        if deleted_skills:
            delete_employee_in_segregation_based_on_deleted_skills(
                deleted_skills, employee_id
            )
        return "Task Executed Successfully"
    except Exception as e:
        raise Exception(
            f"Task failed while updating slots and jobs based on skills update of employee {employee_id}. Error: {str(e)}"
        )


def append_new_employees_in_segregations_based_upon_added_skills(all_segregations):
    from users.models import Employee

    try:

        for segregation in all_segregations:

            segregation_type = get_segregation_type_or_404(
                segregation_type_id=segregation["segregation_id"]
            )
            segregation_skill_ids = set(
                segregation_type.skills.values_list("id", flat=True)
            )
            if len(segregation.get("new_skills", None)) > 0:

                employees_associated_with_new_skills = Employee.objects.filter(
                    skills__in=segregation["new_skills"], is_active=True
                ).distinct()

                added_employees = []
                for emp in employees_associated_with_new_skills:
                    employee_skill_ids = set(emp.skills.values_list("id", flat=True))

                    common_skills_in_addition = segregation_skill_ids.intersection(
                        employee_skill_ids
                    ) - set(segregation["new_skills"])
                    if not common_skills_in_addition:
                        added_employees.append(emp)

                print(
                    f"FOr Segregation {segregation_type.name} Added employees",
                    added_employees,
                )

                for emp in added_employees:
                    append_employee_in_associated_slots(
                        user_id=emp.id, segregation_type=[segregation_type]
                    )
    except Exception as e:
        raise Exception(
            f"An error occurred while adding employees in segregation based upon skills . Error: {str(e)}"
        )


def delete_employee_from_segregations_based_on_deleted_skills_of_segregation(
    all_segregations,
):
    try:
        from users.models import Employee

        for segregation in all_segregations:
            segregation_type = get_segregation_type_or_404(
                segregation_type_id=segregation["segregation_id"]
            )
            segregation_skill_ids = set(
                segregation_type.skills.values_list("id", flat=True)
            )

            if len(segregation.get("deleted_skills", None)) > 0:
                employees_associated_with_deleted_skills = Employee.objects.filter(
                    skills__in=segregation["deleted_skills"], is_active=True
                ).distinct()
                deleted_employees = []
                deleted_jobs = []

                for emp in employees_associated_with_deleted_skills:
                    employee_skill_ids = set(emp.skills.values_list("id", flat=True))

                    common_skills_in_deletion = segregation_skill_ids.intersection(
                        employee_skill_ids
                    ) - set(segregation["deleted_skills"])
                    if not common_skills_in_deletion:
                        deleted_employees.append(emp)
                        jobs = filter_jobs_by_segregation_type_and_employees(
                            segregation_type.id, [emp]
                        )
                        if jobs:
                            deleted_jobs.append({"job": jobs, "employee": emp})

                print(
                    f" For Segregation type {segregation_type.name} ----  Deleted employees",
                    deleted_employees,
                )
                print(
                    f" {segregation_type.name} ----Jobs Associated with those employees and segregations",
                    deleted_jobs,
                )
                for jobs in deleted_jobs:
                    cancel_and_esclate_jobs_to_coordinator(
                        employee=jobs["employee"], delete_jobs=jobs["job"]
                    )

                for emp in deleted_employees:
                    remove_employee_from_slots(
                        employee=emp, segregation_type=[segregation_type]
                    )

    except Exception as e:
        raise Exception(
            f"An error occurred while adding  and deleting employees in/from segregations based upon skills, {str(e)}"
        )


@shared_task(
    queue="default",
    routing_key="task.append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills_of_segregation",
)
def append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills_of_segregation(
    all_segregations,
):
    try:

        append_new_employees_in_segregations_based_upon_added_skills(all_segregations)
        delete_employee_from_segregations_based_on_deleted_skills_of_segregation(
            all_segregations
        )

        return "Task Executed Successfully"
    except Exception as e:
        raise Exception(
            f"An error occurred while adding  and deleting employees in/from segregations based upon skills"
        )


@shared_task(
    queue="default",
    routing_key="task.remove_employee_from_slots_on_date",
)
def remove_employee_from_slots_on_date(
    employee_id, start_date, end_date, segregation_types=None
):
    """
    Removes an employee from all slots between start_date and end_date inclusive.

    Args:
        employee: Employee object
        start_date (datetime.date): Start date for slot removal
        end_date (datetime.date): End date for slot removal
        segregation_types (Optional): A list of segregation types to filter. If None, fetch from helper.
    """
    try:
        removed_slots = []
        employee = get_employee_or_service_provider(employee_id)

        if segregation_types is None:
            segregation_types = get_seggregations_against_employee(employee)

        slot_duration = timedelta(minutes=15)
        start_time = time(0, 0)
        end_time = time(23, 45)

        current_date = start_date
        while current_date <= end_date:
            current_time = datetime.combine(current_date, start_time)
            end_of_day = datetime.combine(current_date, end_time)

            while current_time <= end_of_day:
                slot_end_time = (current_time + slot_duration).time()

                for segregation_type in segregation_types:
                    slot = Slot.objects.filter(
                        segregation_type=segregation_type,
                        start_time=current_time.time(),
                        end_time=slot_end_time,
                        date=current_date,
                    ).first()

                    if slot:
                        is_removed = pop_out_employee_from_slots(
                            slot=slot, employee=employee
                        )
                        if is_removed:
                            removed_slots.append(slot)

                current_time += slot_duration

            current_date += timedelta(days=1)

        print(
            f"Removed employee from {len(removed_slots)} slots between {start_date} and {end_date}."
        )

    except Exception as e:
        print(f"Error removing employee from slots: {str(e)}")


def mark_employees_available_in_slots(job_employees, date_start_time, no_of_hours):

    slots = get_slots_within_range(
        segregation_type_id=job_employees[0].job.segregation_type.id,
        start_time=date_start_time,
        no_of_hours=no_of_hours,
    )
    for slot in slots:
        for employee in job_employees:
            created_slot = SlotEmployee.objects.filter(
                slot=slot, employee=employee.employee
            ).first()
            if created_slot:
                created_slot.job_count = created_slot.job_count + employee.count
                created_slot.save()
            else:
                SlotEmployee.objects.create(
                    slot=slot, employee=employee.employee, job_count=employee.count
                )

            buffer_start_time = date_start_time + timedelta(hours=no_of_hours)
            buffer_end_time = buffer_start_time + timedelta(minutes=30)
            is_buffer_valid = is_within_shift(
                employee.employee,
                buffer_start_time.time(),
                buffer_end_time.time(),
                buffer_start_time.date(),
            )
            if is_buffer_valid:

                buffer_slots = get_slots_within_range_for_buffer(
                    segregation_type_id=job_employees[0].job.segregation_type.id,
                    start_time=buffer_start_time,
                    end_time=buffer_end_time,
                )
                for buffer_slot in buffer_slots:
                    created_buffer_slot = SlotEmployee.objects.filter(
                        slot=buffer_slot, employee=employee.employee
                    ).first()
                    if created_buffer_slot:
                        created_buffer_slot.job_count = (
                            created_buffer_slot.job_count + employee.count
                        )
                        created_buffer_slot.save()
                    else:
                        SlotEmployee.objects.create(
                            slot=buffer_slot,
                            employee=employee.employee,
                            job_count=employee.count,
                        )


@shared_task(queue="nightly", routing_key="nightly.delete_previous_slots")
def delete_previous_slots(target_date=None):
    try:

        if target_date:
            SlotEmployee.objects.filter(slot__date=target_date).delete()
            Slot.objects.filter(date=target_date).delete()
            print(f"Previous slots deleted for {target_date}")
        else:
            today = date.today()
            SlotEmployee.objects.filter(slot__date__lt=today).delete()
            Slot.objects.filter(date__lt=today).delete()
            print("Previous slots deleted")

    except Exception as e:
        print(f"Failed to delete previous slots: {str(e)}")


def get_slots_in_range(start_datetime, end_datetime, base_filter):
    """Returns slot IDs falling within a specified datetime range, used independently for both main and buffer datetime ranges."""

    start_date, start_time_only = start_datetime.date(), start_datetime.time()
    end_date, end_time_only = end_datetime.date(), end_datetime.time()

    qs = Slot.objects.filter(base_filter)

    if end_time_only == datetime.min.time():
        end_date = start_date

    if start_date == end_date and end_time_only == datetime.min.time():
        qs = qs.filter(date=start_date, start_time__gte=start_time_only)

    elif start_date == end_date:
        qs = qs.filter(
            date=start_date,
            start_time__gte=start_time_only,
            end_time__lte=end_time_only,
        ).exclude(end_time=datetime.min.time())

    else:
        qs = qs.filter(
            Q(date=start_date, start_time__gte=start_time_only)
            | Q(date__gt=start_date, date__lt=end_date)
            | Q(date=end_date, end_time__lte=end_time_only)
        ).exclude(Q(date=end_date, end_time=datetime.min.time()))

    return qs.values_list("id", flat=True)
