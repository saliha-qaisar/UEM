import os
from collections import defaultdict
from datetime import datetime, timedelta
from geopy.distance import geodesic
from celery import shared_task

from django.db.models import Prefetch
from django.db import transaction

from jobs.models import SlotEmployee
from jobs.models.job import Job, JobEmployee
from jobs.utils import (
    get_slots_within_range,
    get_selected_slots_with_employees,
    get_slots_within_range_for_buffer,
    get_segregation_type_or_404,
)
from jobs.enums import JobType, JobStatus

from notifications.models import Notification

from users.models import Employee
from users.models.address import Address
from users.enums import DeliveryWorkerSkill
from celery.utils.log import get_task_logger
from notifications.utils import (
    send_silent_notification_to_user,
    push_notification_to_user,
    push_notification_to_coordinators,
    push_real_time_notification_to_user,
)
from dotenv import load_dotenv

load_dotenv(override=True)
RADIUS = int(os.getenv("LOCATION_RADIUS_BOUNDARY", 25))
logger = get_task_logger(__name__)


def get_combined_slots_with_buffer(
    segregation_type_id, start_time, date, number_of_hours
):
    try:

        start_datetime = datetime.combine(date, start_time)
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
        return combined_slots

    except Exception as e:
        logger.error(f"append_or_add_employee: {e}")
        return Exception(
            "get_combined_slots_with_buffer: An error occured while getting the combined buffer slots",
            e,
        )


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
                if slot_employee.job_count > 1:
                    slot_employee.save()
                else:
                    slot_employee.delete()
                    print(f"Removed {employee} from {slot}")

                print(f"Updated job count: {slot_employee.job_count} for {employee}")
            else:
                slot_employee.delete()
                print(f"Removed {employee} from {slot}")

    except SlotEmployee.DoesNotExist:
        print("Employee not found in the slot.")


def append_or_add_employee(job, employee, assign_count=1):
    """
    Add the employee to  the job

    """
    try:
        with transaction.atomic():
            job = Job.objects.get(id=job["id"])
            JobEmployee.objects.update_or_create(
                job=job, employee=employee, count=assign_count
            )
            return True
    except Exception as e:
        logger.error(f"append_or_add_employee: {e}")
        return Exception(
            "append_or_add_employee: An error occured while adding the employees", e
        )


@shared_task(
    bind=True,
    queue="worker_assignment",
    routing_key="worker.assignment.task",
    name="worker_assignment_task",
)
def worker_assignment_task(self, job, booking):
    try:
        radius_km_threshold = RADIUS
        logger.info(f"Starting worker_assignment_task for Job ID: {job['id']}")

        segregation_type_id = job["segregation_type"]["id"]

        segregation_type = get_segregation_type_or_404(segregation_type_id)
        logger.info(f"Segregation Type ID: {segregation_type_id}")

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

        logger.info("Fetching slot with selected employees.")

        slot = get_selected_slots_with_employees(
            segregation_type_id=segregation_type_id,
            start_time=start_datetime,
            no_of_hours=number_of_hours,
        )

        targeted_employees = (
            slot["employees"]
            if len(slot["employees"]) >= number_of_employees
            else slot["serviceproviders"]
        )

        is_target_employee = len(slot["employees"]) >= number_of_employees

        employees = (
            Employee.objects.prefetch_related(
                Prefetch(
                    "addresses",
                    queryset=Address.objects.filter(active=True),
                )
            )
            .filter(id__in=map(int, targeted_employees.keys()))
            .exclude(skills__name=DeliveryWorkerSkill.DELIVERY_WORKER.value)
        )
        logger.info(f"Total employees fetched: {employees.count()}")

        employee_distances = [
            (
                geodesic(
                    job_location,
                    (emp.addresses.first().latitude, emp.addresses.first().longitude),
                ).km,
                emp,
            )
            for emp in employees
            if emp.addresses.exists()
        ]
        employee_distances.sort(key=lambda x: x[0])
        logger.info(f"Employees sorted by distance.")

        sorted_employees = []
        if len(job_skills) <= 1:
            sorted_employees = employee_distances
        else:
            distance_chunks = defaultdict(list)

            for kms, emp in employee_distances:
                chunk_key = (kms // radius_km_threshold) * radius_km_threshold
                distance_chunks[chunk_key].append((kms, emp))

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
        logger.info("Employees sorted by skill match and distance.")

        slots = get_slots_within_range(
            segregation_type_id=segregation_type_id,
            start_time=start_datetime,
            no_of_hours=number_of_hours,
        )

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
        assigned_employees = {}
        total_assigned_count = 0
        for slot_chunk in combined_slots:
            if is_target_employee:
                for emp in sorted_employees[:number_of_employees]:
                    is_employee_added = False
                    if i == 0:
                        append_or_add_employee(job, emp[1])
                        assigned_employees[emp[1].id] = (
                            assigned_employees.get(emp[1].id, 0) + 1
                        )
                        total_assigned_count += 1
                    update_or_remove_employee(slot_chunk, emp[1])

            else:
                remaining_count = number_of_employees

                for emp in sorted_employees:
                    emp_id = emp[1].id
                    workload = slot["serviceproviders"][emp_id]
                    assign_count = min(workload, remaining_count)

                    if assign_count > 0:
                        if i == 0:
                            append_or_add_employee(job, emp[1], assign_count)
                            assigned_employees[emp_id] = (
                                assigned_employees.get(emp_id, 0) + assign_count
                            )
                            total_assigned_count += assign_count

                        update_or_remove_employee(
                            slot_chunk, emp[1], decrement=assign_count
                        )

                        remaining_count -= assign_count

                    if remaining_count == 0:
                        break
            logger.info(
                f"Total employees assigned: {total_assigned_count} => {assigned_employees}"
            )
            i = i + 1
        print("Total Employee Assignment", assigned_employees)
        task_status = "Task Finished"
        job = Job.objects.get(id=job["id"])
        if sum(assigned_employees.values()) < number_of_employees:
            logger.warning(
                "Not enough employees assigned, escalating job to coordinator."
            )

            task_status = (
                "Not enough employees assigned, Escalated the job to coordinator"
            )
            push_notification_to_coordinators(
                title="Job Escalated",
                message=f"{number_of_employees - sum(assigned_employees.values())} Workers required for {job.id} - {job.segregation_type.category.name} job. Please assign worker manually.",
                type="JOB_ESCALATED",
                data_id=job.id,
            )
            job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
            job.save()
        else:
            logger.info("Job assigned successfully, updating status.")
            job.status = JobStatus.EMPLOYEE_ACCEPTED.value
            job.save()

        employee_ids = assigned_employees.keys()

        message = f"Job with id {job.id} assign to you"
        payload = {
            "data_id": str(job.id),
            "type": "job_update",
        }
        for emp_id in employee_ids:

            payload["worker_id"] = str(emp_id)

            emp = Employee.objects.get(id=emp_id)
            push_notification_to_user(
                user=emp,
                title="Job Accepted",
                message=f"You accepted the {job.id} - {job.segregation_type.category.name} job.",
                type="JOB_ACCEPTED",
                data_id=job.id,
            )

            push_notification_to_user(
                user=job.client,
                title="Worker Accepted Your Job",
                message=f"{job.id} - {job.segregation_type.category.name} job created.  Job accepted by {emp.first_name}",
                type="JOB_ACCEPTED",
                data_id=job.id,
            )
            push_real_time_notification_to_user(
                user=job.client,
                title="Worker Assigned",
                body=f"{emp.first_name} accepted {job.segregation_type.category.name} job",
                type="JOB_ACCEPTED",
                data_id=job.id,
            )
            push_real_time_notification_to_user(
                user=emp,
                title="Job Assigned",
                body=f"{job.id} , {job.segregation_type.category.name} Job assigned.",
                type="JOB_ACCEPTED",
                data_id=job.id,
            )
            send_silent_notification_to_user(user=emp, data_payload=payload)
        client_payload = {
            "data_id": str(job.id),
            "type": "job_update",
            "client_id": str(job.client.id),
        }

        send_silent_notification_to_user(user=job.client, data_payload=client_payload)

        return task_status

    except Exception as e:
        logger.exception(
            f"worker_assignment_task: Error occurred while assigning employees for job id {job.id}. {e}"
        )
        self.retry(exc=e, countdown=60)

        return "Error"


from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from datetime import timedelta
from django.utils import timezone

channel_layer = get_channel_layer()


@shared_task(
    bind=True,
    queue="job_assignment",
    routing_key="job.assignment.task",
    name="job_assignment_task",
)
def job_assignment_task(self, job, booking):
    try:
        radius_km_threshold = RADIUS
        logger.info(f"Starting worker_assignment_task for Job ID: {job['id']}")

        segregation_type_id = job["segregation_type"]["id"]

        segregation_type = get_segregation_type_or_404(segregation_type_id)
        logger.info(f"Segregation Type ID: {segregation_type_id}")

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

        logger.info("Fetching slot with selected employees.")

        slot = get_selected_slots_with_employees(
            segregation_type_id=segregation_type_id,
            start_time=start_datetime,
            no_of_hours=number_of_hours,
        )

        targeted_employees = (
            slot["employees"]
            if len(slot["employees"]) >= number_of_employees
            else slot["serviceproviders"]
        )

        is_target_employee = len(slot["employees"]) >= number_of_employees

        employees = (
            Employee.objects.prefetch_related(
                Prefetch(
                    "addresses",
                    queryset=Address.objects.filter(active=True),
                )
            )
            .filter(id__in=map(int, targeted_employees.keys()))
            .exclude(skills__name=DeliveryWorkerSkill.DELIVERY_WORKER.value)
        )
        logger.info(f"Total employees fetched: {employees.count()}")

        employee_distances = [
            (
                geodesic(
                    job_location,
                    (emp.addresses.first().latitude, emp.addresses.first().longitude),
                ).km,
                emp,
            )
            for emp in employees
            if emp.addresses.exists()
        ]
        employee_distances.sort(key=lambda x: x[0])
        logger.info(f"Employees sorted by distance.")

        sorted_employees = []
        if len(job_skills) <= 1:
            sorted_employees = employee_distances
        else:
            distance_chunks = defaultdict(list)

            for kms, emp in employee_distances:
                chunk_key = (kms // radius_km_threshold) * radius_km_threshold
                distance_chunks[chunk_key].append((kms, emp))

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
        logger.info("Employees sorted by skill match and distance.")

        slots = get_slots_within_range(
            segregation_type_id=segregation_type_id,
            start_time=start_datetime,
            no_of_hours=number_of_hours,
        )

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
        assigned_employees = {}
        total_assigned_count = 0
        for slot_chunk in combined_slots:
            if is_target_employee:
                for emp in sorted_employees[:number_of_employees]:
                    is_employee_added = False
                    if i == 0:
                        append_or_add_employee(job, emp[1])
                        assigned_employees[emp[1].id] = (
                            assigned_employees.get(emp[1].id, 0) + 1
                        )
                        total_assigned_count += 1
                    update_or_remove_employee(slot_chunk, emp[1])

            else:
                remaining_count = number_of_employees

                for emp in sorted_employees:
                    emp_id = emp[1].id
                    workload = slot["serviceproviders"][emp_id]
                    assign_count = min(workload, remaining_count)

                    if assign_count > 0:
                        if i == 0:
                            append_or_add_employee(job, emp[1], assign_count)
                            assigned_employees[emp_id] = (
                                assigned_employees.get(emp_id, 0) + assign_count
                            )
                            total_assigned_count += assign_count

                        update_or_remove_employee(
                            slot_chunk, emp[1], decrement=assign_count
                        )

                        remaining_count -= assign_count

                    if remaining_count == 0:
                        break
            logger.info(
                f"Total employees assigned: {total_assigned_count} => {assigned_employees}"
            )
            i = i + 1
        print("Total Employee Assignment", assigned_employees)

        job = Job.objects.get(id=job["id"])

        employee_ids = assigned_employees.keys()

        expiry_minutes = 40
        expires_at = timezone.now() + timedelta(minutes=expiry_minutes)

        for emp_id in employee_ids:
            emp = Employee.objects.get(id=emp_id)
            async_to_sync(channel_layer.group_send)(
                f"employee_{emp_id}",
                {
                    "type": "send_job_request",
                    "title": "Job Request",
                    "message": f"{job.client.first_name} requested {job.segregation_type.category.name} job.",
                    "expires_at": expires_at.isoformat(),
                    "job_id": job.id,
                },
            )

        job_assignment_check_task.apply_async(
            (job, no_of_employee), countdown=expiry_minutes * 60
        )
        task_status = "Task Finished"

        return task_status

    except Exception as e:
        logger.exception(
            f"worker_assignment_task: Error occurred while assigning employees for job id {job.id}. {e}"
        )
        self.retry(exc=e, countdown=60)

        return "Error"


@shared_task(
    bind=True,
)
def job_assignment_check_task(self, job_id):
    pass
