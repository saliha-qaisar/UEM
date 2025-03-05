from collections import defaultdict
from datetime import datetime, timedelta
from celery import shared_task
import time
from jobs.models import SlotEmployee
from jobs.models.job import Job
from jobs.utils import (
    get_slots_within_range,
    get_selected_slots_with_employees,
    get_slots_within_range_for_buffer,
)
from jobs.enums import JobType, JobStatus
from geopy.distance import geodesic

from users.models import Employee


from django.db import transaction


def update_or_remove_employee(slot, employee, decrement=1):
    """
    Updates the job count of an employee in a slot.
    If the job count reaches 0, the employee is removed from the slot.
    """
    try:
        with transaction.atomic():
            slot_employee = SlotEmployee.objects.get(slot=slot, employee=employee)

            if slot_employee.job_count > 1:
                slot_employee.job_count -= decrement
                slot_employee.save()
                if slot_employee.job_count == 0:
                    slot_employee.delete()
                    print(f"Removed {employee} from {slot}")

                print(f"Updated job count: {slot_employee.job_count} for {employee}")
            else:
                slot_employee.delete()
                print(f"Removed {employee} from {slot}")

    except SlotEmployee.DoesNotExist:
        print("Employee not found in the slot.")


def append_or_add_employee(job, employee):
    """
    Add the employee to  the job

    """
    try:
        with transaction.atomic():
            job = Job.objects.get(id=job["id"])
            job.employees.add(employee)
            job.save()
            return True
    except Exception as e:
        print("An error occured while adding the employees", e)
        return True


def worker_assignment_task(job, booking):
    radius_km_threshold = 10
    segregation_type_id = job["segregation_type"]["id"]

    start_time = booking["start_time"]
    date = booking["date"]

    start_time = datetime.strptime(start_time, "%H:%M:%S").time()
    date = datetime.strptime(date, "%Y-%m-%d").date()
    start_datetime = datetime.combine(date, start_time)

    number_of_hours = job["no_of_hours"]
    number_of_employees = job["no_of_employees"]

    if JobType.FIXED == job["segregation_type"]["job_type"]:
        number_of_hours = job["segregation_type"]["no_of_hours"]
        number_of_employees = job["segregation_type"]["no_of_employees"]

    job_skills = set(skill["id"] for skill in job["segregation_type"]["skills"])
    job_location = (job["latitude"], job["longitude"])

    slot = get_selected_slots_with_employees(
        segregation_type_id=segregation_type_id,
        start_time=start_datetime,
        no_of_hours=number_of_hours,
    )

    targeted_employees = []
    is_target_employee = True

    if (
        len(slot["employees"].keys()) > 0
        and len(slot["employees"].keys()) >= number_of_employees
    ):
        targeted_employees = slot["employees"]
    else:
        is_target_employee = False
        targeted_employees = slot["serviceproviders"]

    employee_distances = []

    for i in targeted_employees.keys():
        emp = Employee.objects.prefetch_related("addresses").get(id=int(i))

        first_address = emp.addresses.first()
        if (
            not first_address
            or first_address.latitude is None
            or first_address.longitude is None
        ):
            print(f"Skipping {emp.id} - {emp.first_name}: Missing location data")
            continue
        lat = float(first_address.latitude)
        lon = float(first_address.longitude)

        emp_location = (lat, lon)
        kms = geodesic(job_location, emp_location).km

        employee_distances.append((kms, emp))

    employee_distances.sort(key=lambda x: x[0])
    sorted_employees = []
    if len(job_skills) <= 1:
        sorted_employees = employee_distances
    else:
        distance_chunks = defaultdict(list)

        for kms, emp in employee_distances:
            chunk_key = (kms // radius_km_threshold) * radius_km_threshold
            distance_chunks[chunk_key].append((kms, emp))

        sorted_employees = []

        for chunk in sorted(distance_chunks.keys()):
            employees_in_chunk = distance_chunks[chunk]

            employee_skill_matches = []

            for kms, emp in employees_in_chunk:
                emp_skills = set(emp.skills.values_list("id", flat=True))
                common_skills_count = len(emp_skills & job_skills)
                employee_skill_matches.append((common_skills_count, kms, emp))

            employee_skill_matches.sort(reverse=True, key=lambda x: x[0])

            sorted_employees.extend(
                [(kms, emp) for _, kms, emp in employee_skill_matches]
            )

    slots = get_slots_within_range(
        segregation_type_id=segregation_type_id,
        start_time=start_datetime,
        no_of_hours=number_of_hours,
    )
    #### Creating Buffer of 30 Minutes
    start_buffer_datetime = datetime.combine(date, start_time) + timedelta(
        hours=number_of_hours
    )
    end_buffer_datetime = start_buffer_datetime + timedelta(minutes=30)

    buffer_slots = get_slots_within_range_for_buffer(
        segregation_type_id=segregation_type_id,
        start_time=start_buffer_datetime,
        end_time=end_buffer_datetime,
    )

    combined_slots = slots | buffer_slots

    i = 0
    assigned_employees = {}  # Dictionary to track assigned employees and their counts
    total_assigned_count = 0
    for slot_chunk in combined_slots:
        if is_target_employee:
            for emp in sorted_employees[:number_of_employees]:
                is_employee_added = False
                if i == 0:
                    is_employee_added = append_or_add_employee(job, emp[1])
                if is_employee_added:
                    update_or_remove_employee(slot_chunk, emp[1])
                    assigned_employees[emp[1].id] = (
                        assigned_employees.get(emp[1].id, 0) + 1
                    )
                    total_assigned_count += 1
        else:
            remaining_count = number_of_employees

            for emp in sorted_employees:
                emp_id = emp[1].id
                workload = slot["serviceproviders"][emp_id]
                assign_count = min(workload, remaining_count)

                if assign_count > 0:
                    is_employee_added = False
                    if i == 0:
                        is_employee_added = append_or_add_employee(job, emp[1])

                    if is_employee_added:
                        update_or_remove_employee(
                            slot_chunk, emp[1], decrement=assign_count
                        )
                        assigned_employees[emp_id] = (
                            assigned_employees.get(emp_id, 0) + assign_count
                        )
                        total_assigned_count += assign_count
                        remaining_count -= assign_count

                if remaining_count == 0:
                    break
        i = i + 1
    print("Total Employee Assignment", assigned_employees)
    if sum(assigned_employees.values()) < number_of_employees:
        job = Job.objects.get(id=job["id"])
        job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
        job.save()
    return "Task Finished"
