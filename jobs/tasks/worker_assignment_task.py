import os
import json
from django.utils.timezone import now
from collections import defaultdict
from datetime import datetime, timedelta
from geopy.distance import geodesic
from celery import shared_task

from django.db.models import Prefetch, Count, Q, Sum
from django.db.models.functions import Coalesce
from django.db import transaction
from django.utils import timezone
from django.core.serializers.json import DjangoJSONEncoder

from jobs.models import SlotEmployee, SegregationType
from jobs.models.job import Job, JobEmployee
from jobs.utils import (
    get_slots_within_range,
    get_selected_slots_with_employees,
    get_slots_within_range_for_buffer,
    get_job_employees,
    get_slots_in_range,
    is_within_shift,
)
from jobs.enums import JobType, JobStatus, EmployeeJobStatus
from jobs.serializers import JobEmployeeBasicSerializer


from users.models import Employee
from users.models.address import Address
from users.enums import DeliveryWorkerSkill, UserTypes
from users.utils import clean_error_message

from celery.utils.log import get_task_logger
from notifications.utils import (
    send_silent_notification_to_user,
    push_notification_to_coordinators,
    push_notification_to_user,
)

from dotenv import load_dotenv
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

channel_layer = get_channel_layer()

load_dotenv(override=True)
RADIUS = int(os.getenv("LOCATION_RADIUS_BOUNDARY", 25))
logger = get_task_logger(__name__)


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


def update_or_remove_employee_slots(
    job, employee, count, start_time=None, number_of_hours=None
):
    """Updates or removes an employee's slot assignments for relevant segregation types based on job duration."""

    try:
        from jobs.utils import get_job_hours
        from jobs.models import SegregationType, SlotEmployee

        segregations = list(
            SegregationType.objects.filter(
                skills__in=employee.skills.all(), is_active=True
            )
            .distinct()
            .values_list("id", flat=True)
        )

        print(f"{len(segregations)} segregation types found for {employee}")
        if not segregations:
            return None

        if not start_time or not number_of_hours:
            number_of_hours = int(get_job_hours(job))
            start_time = job.booking.start_time

        date = job.booking.date
        start_datetime = datetime.combine(date, start_time)
        end_datetime = start_datetime + timedelta(hours=number_of_hours)

        buffer_start_datetime = end_datetime
        buffer_end_datetime = buffer_start_datetime + timedelta(minutes=30)

        base_filter = Q(segregation_type_id__in=segregations)
        slot_ids = []

        slot_ids = list(
            get_slots_in_range(start_datetime, end_datetime, base_filter)
        ) + list(
            get_slots_in_range(buffer_start_datetime, buffer_end_datetime, base_filter)
        )

        print(f"{len(slot_ids)} slots found for {len(segregations)} segregation types")
        if not slot_ids:
            return None

        with transaction.atomic():
            slot_employees = list(
                SlotEmployee.objects.select_related("slot", "employee").filter(
                    slot_id__in=slot_ids, employee=employee
                )
            )
            to_update, to_delete = [], []

            print(f"Employee found in {len(slot_employees)}/{len(slot_ids)} slots.")
            if not slot_employees:
                return None

            for se in slot_employees:
                new_count = se.job_count - count
                if new_count > 0:
                    se.job_count = new_count
                    to_update.append(se)
                    print(
                        f"Decremented job count in {se.slot} by {count} for employee {employee}"
                    )
                else:
                    to_delete.append(se.id)
                    print(f"Removed employee {employee} from {se.slot}")

            if to_update:
                SlotEmployee.objects.bulk_update(to_update, ["job_count"])
            if to_delete:
                SlotEmployee.objects.filter(id__in=to_delete).delete()

    except Exception as e:
        err_message = clean_error_message(str(e))
        print(
            f"update_or_remove_employee_slots: An error occurred while removing employee {err_message}."
        )
        return None


@shared_task(
    bind=True,
    queue="job_assignment",
    routing_key="job.assignment.update_or_add_employee_slots",
    name="update_or_add_employee_slots",
)
def update_or_add_employee_slots(
    self, job_id, employee_id, count, start_time=None, number_of_hours=None
):
    """Updates or adds an employee's slot assignments for relevant segregation types based on job duration."""

    try:

        from jobs.utils import get_job_hours
        from jobs.models import SegregationType, SlotEmployee

        job = Job.objects.get(id=job_id)
        employee = Employee.objects.get(id=employee_id)

        segregations = list(
            SegregationType.objects.filter(
                skills__in=employee.skills.all(), is_active=True
            )
            .distinct()
            .values_list("id", flat=True)
        )

        logger.info(f"{len(segregations)} segregation types found for {employee}")
        if not segregations:
            return None

        if not start_time or not number_of_hours:
            number_of_hours = int(get_job_hours(job))
            start_time = job.booking.start_time

        date = job.booking.date
        start_datetime = datetime.combine(date, start_time)
        end_datetime = start_datetime + timedelta(hours=number_of_hours)

        buffer_start_datetime = end_datetime
        buffer_end_datetime = buffer_start_datetime + timedelta(minutes=30)

        is_buffer_valid = is_within_shift(
            employee,
            buffer_start_datetime.time(),
            buffer_end_datetime.time(),
            buffer_start_datetime.date(),
        )

        base_filter = Q(segregation_type_id__in=segregations)

        slot_ids = list(get_slots_in_range(start_datetime, end_datetime, base_filter))

        if is_buffer_valid:
            slot_ids += list(
                get_slots_in_range(
                    buffer_start_datetime, buffer_end_datetime, base_filter
                )
            )

        logger.info(
            f"{len(slot_ids)} slots found for {len(segregations)} segregation types"
        )
        if not slot_ids:
            return None

        with transaction.atomic():
            existing_slot_employees = {
                se.slot_id: se
                for se in SlotEmployee.objects.select_related(
                    "slot", "employee"
                ).filter(slot_id__in=slot_ids, employee=employee)
            }

            to_update = []
            to_create = []

            for slot_id in slot_ids:
                if slot_id in existing_slot_employees:
                    if employee._get_user_type() == UserTypes.SERVICE_PROVIDER.value:
                        se = existing_slot_employees[slot_id]
                        se.job_count += count
                        to_update.append(se)
                        logger.info(
                            f"Incremented job count in slot {slot_id} by {count} for employee {employee}"
                        )
                else:
                    to_create.append(
                        SlotEmployee(
                            slot_id=slot_id,
                            employee=employee,
                            job_count=count,
                        )
                    )
                    logger.info(
                        f"Added employee {employee} to slot {slot_id} with count {count}."
                    )

            if to_update:
                SlotEmployee.objects.bulk_update(to_update, ["job_count"])
            if to_create:
                SlotEmployee.objects.bulk_create(to_create)

            return "Task Finished"
    except Exception as e:
        err_message = clean_error_message(str(e))
        logger.exception(
            f"update_or_add_employee_slots: An error occurred while adding employee {err_message}."
        )
        self.retry(exc=e, countdown=60)
        return f"Error - {err_message}."


@shared_task(
    bind=True,
    queue="job_assignment",
    routing_key="job.assignment.worker_assignment_task",
    name="worker_assignment_task",
)
def worker_assignment_task(self, job, booking):
    try:
        radius_km_threshold = RADIUS
        logger.info(f"Job ID: {job['id']} - Starting worker_assignment_task.")

        segregation_type_id = job["segregation_type"]["id"]

        logger.info(f"Job ID: {job['id']} - Segregation Type ID: {segregation_type_id}")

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

        logger.info(f"Job ID: {job['id']} - Fetching slot with selected employees.")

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
        logger.info(f"Job ID: {job['id']} - Total workers fetched: {employees.count()}")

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

        employee_distances = [
            (kms, emp) for kms, emp in employee_distances if kms <= radius_km_threshold
        ]
        employee_distances.sort(key=lambda x: x[0])
        logger.info(f"Job ID: {job['id']} - Workers sorted by distance.")

        sorted_employees = []
        if len(job_skills) <= 1:
            sorted_employees = employee_distances
        else:
            for kms, emp in employee_distances:
                emp_skills = set(emp.skills.values_list("id"), flat=True)
                common_skills_count = len(emp_skills & job_skills)
                sorted_employees.append((common_skills_count, kms, emp))

            sorted_employees.sort(key=lambda x: (-x[0], x[1]))
            sorted_employees = [(kms, emp) for _, kms, emp in sorted_employees]

        logger.info(
            f"Job ID: {job['id']} - Workers sorted by skill match and distance."
        )

        # slots = get_slots_within_range(
        #     segregation_type_id=segregation_type_id,
        #     start_time=start_datetime,
        #     no_of_hours=number_of_hours,
        # )

        # start_buffer_datetime = datetime.combine(date, start_time) + timedelta(
        #     hours=number_of_hours
        # )
        # end_buffer_datetime = start_buffer_datetime + timedelta(minutes=30)

        # buffer_slots = get_slots_within_range_for_buffer(
        #     segregation_type_id=segregation_type_id,
        #     start_time=start_buffer_datetime,
        #     end_time=end_buffer_datetime,
        # )

        # combined_slots = slots | buffer_slots

        assigned_employees = {}
        total_assigned_count = 0

        for kms, emp in sorted_employees:
            append_or_add_employee(job, emp)
            assigned_employees[emp.id] = assigned_employees.get(emp.id, 0) + 1
            total_assigned_count += 1

        logger.info(
            f"Job ID: {job['id']} - Total workers Request: {total_assigned_count} => {assigned_employees}"
        )
        print(f"Job ID: {job['id']} - Total workers Request", assigned_employees)

        # for slot_chunk in combined_slots:
        #     if is_target_employee:
        #         for kms, emp in sorted_employees:
        #             if i == 0:
        #                 append_or_add_employee(job, emp[1])
        #                 assigned_employees[emp[1].id] = (
        #                     assigned_employees.get(emp[1].id, 0) + 1
        #                 )
        #                 total_assigned_count += 1
        #     else:
        #         remaining_count = number_of_employees

        #         for emp in sorted_employees:
        #             emp_id = emp[1].id
        #             workload = slot["serviceproviders"][emp_id]
        #             assign_count = min(workload, remaining_count)

        #             if assign_count > 0:
        #                 if i == 0:
        #                     append_or_add_employee(job, emp[1], assign_count)
        #                     assigned_employees[emp_id] = (
        #                         assigned_employees.get(emp_id, 0) + assign_count
        #                     )
        #                     total_assigned_count += assign_count

        #                 remaining_count -= assign_count

        #             if remaining_count == 0:
        #                 break

        job = Job.objects.get(id=job["id"])

        employee_ids = assigned_employees.keys()
        task_status = "Task Finished"

        if sum(assigned_employees.values()) < number_of_employees:
            logger.warning(
                f"Job ID: {job.id} - Not enough workers requested, escalating job to coordinator."
            )
            job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
            job.save(update_fields=["status"])
            push_notification_to_coordinators(
                title="Job Escalated",
                message=f"{number_of_employees - sum(assigned_employees.values())} Workers required for {job.id} - {job.segregation_type.category.name} job. Please assign worker manually.",
                type="JOB_ESCALATED",
                data_id=job.id,
            )
            task_status = f"Job ID: {job.id} - Not enough workers requested, Escalated the job to coordinator."
        else:
            job.status = JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value
            job.save(update_fields=["status"])

        if employee_ids:
            expiry_times = []

            for emp_id in employee_ids:
                emp = Employee.objects.get(id=emp_id)
                job_emp = JobEmployee.objects.get(
                    job=job,
                    employee=emp,
                    status=EmployeeJobStatus.PENDING_REQUEST.value,
                )
                expiry_times.append(job_emp.expiry_at)

                job_emp_data = JobEmployeeBasicSerializer(job_emp).data
                safe_data = json.loads(json.dumps(job_emp_data, cls=DjangoJSONEncoder))
                logger.info(
                    f"Job ID: {job.id} - Sending job request to worker {emp.id} through websockets."
                )
                async_to_sync(channel_layer.group_send)(
                    f"worker_{emp_id}",
                    {
                        "type": "broadcast_job_request_handler",
                        "data": safe_data,
                    },
                )

            now = timezone.now()

            if expiry_times:
                latest_expiry = max(expiry_times)
                countdown_seconds = max(
                    40 * 60, int((latest_expiry - now).total_seconds())
                )
            else:
                countdown_seconds = 40 * 60

            post_expiry_job_checkup_task.apply_async(
                args=(job.id,),
                countdown=countdown_seconds,
            )
            task_status = task_status + f" Requested workers ids: {employee_ids}"

        return task_status

    except Exception as e:
        err_message = clean_error_message(str(e))
        logger.exception(
            f"worker_assignment_task: Error occurred while assigning employees for job {err_message}"
        )
        self.retry(exc=e, countdown=60)

        return f"Error - {err_message}."


@shared_task(
    bind=True,
    queue="job_assignment",
    routing_key="job.assignment.post_expiry_job_checkup_task",
    name="post_expiry_job_checkup_task",
)
def post_expiry_job_checkup_task(self, job_id):
    try:
        logger.info(f"Job ID: {job_id} - Starting post-expiry checkup.")
        with transaction.atomic():
            job = Job.objects.select_related(
                "client", "segregation_type__category"
            ).get(id=job_id)
            logger.info(f"Job ID: {job.id} - Current Job Status {job.status}")
            if job.status not in [
                JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                JobStatus.ESCALATED_TO_COORDINATOR.value,
                JobStatus.EMPLOYEE_ACCEPTED.value,
                JobStatus.EMPLOYEE_ARRIVING.value,
                JobStatus.IN_PROGRESS.value,
                JobStatus.COMPLETED.value,
                JobStatus.PENDING_FEEDBACK.value,
            ]:
                logger.info(
                    f"Job ID: {job.id} - Skipped post-expiry checkup as job is {job.status}."
                )
                return f"Job ID: {job.id} - Skipped post-expiry checkup as job is {job.status}."

            else:
                number_of_employees = int(get_job_employees(job))
                accepted_count = (
                    JobEmployee.objects.filter(
                        job=job,
                        status__in=[
                            EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                            EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                            EmployeeJobStatus.IN_PROGRESS.value,
                            EmployeeJobStatus.COMPLETED.value,
                        ],
                    ).aggregate(total=Sum("count"))["total"]
                    or 0
                )

                pending_job_employees = JobEmployee.objects.filter(
                    job=job, status=EmployeeJobStatus.PENDING_REQUEST.value
                )
                for job_emp in pending_job_employees:
                    job_emp.status = EmployeeJobStatus.EXPIRED.value
                    job_emp.save(update_fields=["status"])
                    employee_payload = {
                        "data_id": str(job.id),
                        "type": "job_expired",
                        "user_id": str(job_emp.employee.id),
                    }
                    transaction.on_commit(
                        lambda: send_silent_notification_to_user(
                            user=job_emp.employee, data_payload=employee_payload
                        )
                    )

                logger.info(
                    f"Job ID: {job.id} - {accepted_count}/{number_of_employees} employees accepted."
                )

                if accepted_count == number_of_employees:
                    logger.info(
                        f"Job ID: {job.id} - Required workers accepted the job request."
                    )
                    task_status = (
                        f"Job ID: {job.id} - Required workers accepted the job request."
                    )

                    if job.status in [
                        JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                        JobStatus.ESCALATED_TO_COORDINATOR.value,
                    ]:
                        job.status = JobStatus.EMPLOYEE_ACCEPTED.value
                        job.save(update_fields=["status"])
                        client_payload = {
                            "data_id": str(job.id),
                            "type": "job_update",
                            "user_id": str(job.client.id),
                        }

                        transaction.on_commit(
                            lambda: send_silent_notification_to_user(
                                user=job.client, data_payload=client_payload
                            )
                        )

                        logger.info(
                            f"Job ID: {job.id} - Notification sent to Client {job.client.id}."
                        )
                        task_status = (
                            task_status
                            + f" Notification sent to Client {job.client.id}."
                        )
                    else:
                        logger.info(
                            f"Job ID: {job.id} - Did not notify client as job is {job.status}.."
                        )
                        task_status = (
                            task_status
                            + f" Did not notify client as job is {job.status}."
                        )
                else:
                    logger.info(
                        f"Job ID: {job.id} - Required workers did not accept the job request."
                    )
                    task_status = f"Job ID: {job.id} - Required workers did not accept the job request."

                    if job.status != JobStatus.ESCALATED_TO_COORDINATOR.value:
                        job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                        job.save(update_fields=["status"])
                        logger.info(
                            f"Job ID: {job.id} - Escalated the job to coordinator."
                        )
                        task_status = task_status + " Escalated the job to coordinator."

                        transaction.on_commit(
                            lambda: push_notification_to_coordinators(
                                title="Job Escalated",
                                message=f"{number_of_employees - accepted_count} Workers required for {job.id} - {job.segregation_type.category.name} job. Please assign worker manually.",
                                type="JOB_ESCALATED",
                                data_id=job.id,
                            )
                        )
                    else:
                        logger.info(
                            f"Job ID: {job.id} - Job has been already escalated to coordinator."
                        )
                        task_status = (
                            task_status
                            + " Job has been already escalated to coordinator."
                        )

            return task_status

    except Exception as e:
        err_message = clean_error_message(str(e))
        logger.exception(
            f"post_expiry_job_checkup_task: Error while performing post-expiry checkup for Job {job_id}: {err_message}"
        )
        self.retry(exc=e, countdown=60)

        f"Error - {err_message}."


@shared_task(
    bind=True,
    queue="job_assignment",
    routing_key="job.assignment.pre_expiry_job_checkup_task",
    name="pre_expiry_job_checkup_task",
)
def pre_expiry_job_checkup_task(self, job_id):
    try:
        logger.info(f"Job ID: {job_id} - Starting pre-expiry checkup.")

        with transaction.atomic():
            job = Job.objects.select_related(
                "client", "segregation_type__category"
            ).get(id=job_id)
            logger.info(f"Job ID: {job.id} - Current Job Status {job.status}")
            if job.status not in [
                JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                JobStatus.ESCALATED_TO_COORDINATOR.value,
                JobStatus.EMPLOYEE_ACCEPTED.value,
                JobStatus.EMPLOYEE_ARRIVING.value,
                JobStatus.IN_PROGRESS.value,
                JobStatus.COMPLETED.value,
                JobStatus.PENDING_FEEDBACK.value,
            ]:
                logger.info(
                    f"Job ID: {job.id} - Skipped pre-expiry checkup as job is {job.status}."
                )
                return f"Job ID: {job.id} - Skipped pre-expiry checkup as job is {job.status}."

            else:
                number_of_employees = int(get_job_employees(job))
                task_status = "The required number of employees have not accepted the job request yet. Pending requests are still under review."
                counts = JobEmployee.objects.filter(job=job).aggregate(
                    accepted=Coalesce(
                        Sum(
                            "count",
                            filter=Q(
                                status__in=[
                                    EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                                    EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                                    EmployeeJobStatus.IN_PROGRESS.value,
                                    EmployeeJobStatus.COMPLETED.value,
                                ]
                            ),
                        ),
                        0,
                    ),
                    pending=Count(
                        "id", filter=Q(status=EmployeeJobStatus.PENDING_REQUEST.value)
                    ),
                )

                accepted_count = counts["accepted"]
                pending_count = counts["pending"]

                logger.info(
                    f"Job ID: {job.id} - {accepted_count}/{number_of_employees} employees accepted."
                )

                if accepted_count == number_of_employees:
                    pending_job_employees = JobEmployee.objects.filter(
                        job=job, status=EmployeeJobStatus.PENDING_REQUEST.value
                    )
                    for job_emp in pending_job_employees:
                        job_emp.status = EmployeeJobStatus.INVALID.value
                        job_emp.save(update_fields=["status"])
                        employee_payload = {
                            "data_id": str(job.id),
                            "type": "job_acceptance_complete",
                            "user_id": str(job_emp.employee.id),
                        }
                        transaction.on_commit(
                            lambda: send_silent_notification_to_user(
                                user=job_emp.employee, data_payload=employee_payload
                            )
                        )

                    logger.info(
                        f"Job ID: {job.id} - Required workers accepted the job request."
                    )
                    task_status = (
                        f"Job ID: {job.id} - Required workers accepted the job request."
                    )

                    if job.status in [
                        JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                        JobStatus.ESCALATED_TO_COORDINATOR.value,
                    ]:
                        job.status = JobStatus.EMPLOYEE_ACCEPTED.value
                        job.save(update_fields=["status"])
                        client_payload = {
                            "data_id": str(job.id),
                            "type": "job_update",
                            "user_id": str(job.client.id),
                        }

                        transaction.on_commit(
                            lambda: send_silent_notification_to_user(
                                user=job.client, data_payload=client_payload
                            )
                        )

                        logger.info(
                            f"Job ID: {job.id} - Notification sent to Client {job.client.id}."
                        )
                        task_status = (
                            task_status
                            + f" Notification sent to Client {job.client.id}."
                        )
                    else:
                        logger.info(
                            f"Job ID: {job.id} - Did not notify client as job is {job.status}.."
                        )
                        task_status = (
                            task_status
                            + f" Did not notify client as job is {job.status}."
                        )

                elif pending_count == 0:

                    logger.info(f"Job ID: {job.id} - No pending requests.")
                    task_status = f"Job ID: {job.id} - No pending requests."

                    if job.status != JobStatus.ESCALATED_TO_COORDINATOR.value:
                        job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                        job.save(update_fields=["status"])
                        logger.info(
                            f"Job ID: {job.id} - Escalated the job to coordinator."
                        )
                        task_status = task_status + " Escalated the job to coordinator."
                        transaction.on_commit(
                            lambda: push_notification_to_coordinators(
                                title="Job Escalated",
                                message=f"{number_of_employees - accepted_count} Workers required for {job.id} - {job.segregation_type.category.name} job. Please assign worker manually.",
                                type="JOB_ESCALATED",
                                data_id=job.id,
                            )
                        )
                    else:
                        logger.info(
                            f"Job ID: {job.id} - Job has been already escalated to coordinator."
                        )
                        task_status = (
                            task_status
                            + " Job has been already escalated to coordinator."
                        )

        return task_status
    except Exception as e:
        err_message = clean_error_message(str(e))
        logger.exception(
            f"pre_expiry_job_checkup_task: Error while performing pre-expiry checkup for Job {job_id}: {err_message}"
        )
        self.retry(exc=e, countdown=60)
        return f"Error - {err_message}."


@shared_task(
    bind=True,
    queue="nightly",
    routing_key="nightly.auto_reschedule_overdue_jobs_task",
)
def auto_reschedule_overdue_jobs_task(self):
    """
    Automatically marks overdue jobs for rescheduling and notifies clients.
    """
    try:
        current_datetime = now()
        current_date = current_datetime.date()
        current_time = current_datetime.time()

        logger.info(f"Starting task on {current_date}.")

        overdue_jobs = (
            Job.objects.select_related("booking", "client")
            .filter(
                status__in=[
                    JobStatus.PENDING_SCHEDULING.value,
                    JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value,
                    JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                    JobStatus.ESCALATED_TO_COORDINATOR.value,
                    JobStatus.EMPLOYEE_ACCEPTED.value,
                ]
            )
            .filter(
                Q(booking__date__lt=current_date)
                | Q(booking__date=current_date, booking__start_time__lt=current_time)
            )
            .distinct()
        )

        logger.info(f"Found {overdue_jobs.count()} overdue jobs.")

        for job in overdue_jobs:
            try:
                with transaction.atomic():
                    JobEmployee.objects.filter(job=job).delete()
                    job.status = JobStatus.PENDING_RESCHEDULING.value
                    job.save(update_fields=["status"])
                    service_type = (
                        job.segregation_type.name if job.segregation_type else ""
                    )
                    service_date = (
                        job.booking.date.strftime("%d %b %Y") if job.booking else ""
                    )
                    transaction.on_commit(
                        lambda: push_notification_to_user(
                            user=job.client,
                            title="Service Not Completed",
                            message=f"Your {service_type} service on {service_date} wasn't completed. Please reschedule or cancel the job.",
                            type="SERVICE_NOT_COMPLETED",
                            data_id=job.id,
                        )
                    )

                    logger.info(
                        f"Job {job.id} marked for rescheduling and client notified."
                    )

            except Exception as e:
                err_message = clean_error_message(str(e))
                logger.exception(
                    f"auto_reschedule_overdue_jobs_task: Error processing job {job.id} - {err_message}"
                )

        logger.info(f"Task finished - processed {overdue_jobs.count()} overdue jobs.")
        return f"Task finished - processed {overdue_jobs.count()} overdue jobs."

    except Exception as e:
        err_message = clean_error_message(str(e))
        logger.exception(f"auto_reschedule_overdue_jobs_task: Error - {err_message}.")
        self.retry(exc=e, countdown=60)
        return f"Error - {err_message}."
