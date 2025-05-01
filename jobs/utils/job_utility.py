from datetime import datetime, timezone, timedelta
from django.db.models import Prefetch, Count, Q
from rest_framework.exceptions import ValidationError


from inventories.enums.inventory_request_status import InventoryRequestStatus
from inventories.utils.inventory_request_util import get_used_inventory_of_job
from jobs.enums import JobStatus, JobType, JobResponse, EmployeeJobStatus
from jobs.constants import (
    CLIENT_VALID_STATUSES,
    EMPLOYEE_VALID_STATUSES,
)
from jobs.models import Job, JobEmployee, Category, SegregationType

from users.utils.user_utility import get_user_by_id, get_user_from_token
from users.enums import EmployeePaymentType, UserTypes

from inventories.utils import (
    get_assigned_inventory_of_job,
    get_pending_assignment_inventory_of_job,
    get_pending_payment_inventory_of_job,
    get_inventory_price_against_a_job,
)


def get_jobs_by_type(job_sub_category_type_id):
    """
    Helper function to retrieve jobs based on Seggregation type.
    """
    return (
        Job.objects.filter(Segregation_type__id=job_sub_category_type_id)
        .exclude(status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value])
        .distinct()
    )


def get_jobs_against_sub_category(job_sub_category_type_id):
    """
    Helper function to retrieve jobs based on Sub Category Type id.
    """
    return (
        Job.objects.filter(Segregation_type__category__id=job_sub_category_type_id)
        .exclude(status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value])
        .distinct()
    )


def get_jobs_against_category(job_category_type_id):
    """
    Helper function to retrieve jobs based on Category Type id.
    """
    return (
        Job.objects.filter(
            Segregation_type__category__parent_category__id=job_category_type_id
        )
        .exclude(status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value])
        .distinct()
    )


def convert_epoch_to_datetime(timestamp_ms):
    if not timestamp_ms or not timestamp_ms.isdigit() or len(timestamp_ms) != 13:
        raise Exception(
            "Invalid scheduled_time format. It should be a 13-digit integer representing milliseconds since epoch."
        )

    scheduled_time = datetime.fromtimestamp(int(timestamp_ms) / 1000.0, tz=timezone.utc)
    scheduled_time = scheduled_time.replace(tzinfo=None, microsecond=0)

    if scheduled_time.minute % 15 != 0:
        raise Exception(
            "scheduled_time must be aligned to a 15-minute interval (e.g., 14:45, 20:00, 1:30)."
        )

    return scheduled_time


def get_category_hierarchy(job):
    category = job.segregation_type.category if job.segregation_type else None
    category_hierarchy = []

    while category:
        category_hierarchy.append(category.name)
        category = category.parent_category

    return category_hierarchy


def get_client_jobs(client_id):
    client = get_user_by_id(client_id)
    jobs = (
        Job.objects.filter(client=client, status__in=CLIENT_VALID_STATUSES)
        .select_related("segregation_type", "segregation_type__category", "booking")
        .prefetch_related(
            Prefetch(
                "jobemployee_set",
                queryset=JobEmployee.objects.select_related("employee"),
                to_attr="assigned_employees",
            )
        )
    )

    return jobs


def get_jobs_against_job_employees(job_employees):
    return (
        Job.objects.filter(id__in=job_employees.values_list("job_id", flat=True))
        .select_related("segregation_type", "segregation_type__category", "booking")
        .prefetch_related(
            Prefetch(
                "jobemployee_set",
                queryset=JobEmployee.objects.select_related("employee"),
                to_attr="assigned_employees",
            )
        )
    )


def get_job_hours(job):
    return (
        job.no_of_hours
        if job.segregation_type.job_type == JobType.HOURLY.value
        else job.segregation_type.no_of_hours
    )


def get_employee_earning_against_job(job, employee_id):
    job_employee = job.employees.filter(id=employee_id).first()

    no_of_hours = get_job_hours(job)

    if job_employee.payment_type == EmployeePaymentType.HOURLY.value:
        earning = job_employee.payment_type_additional_pay * int(no_of_hours)
    elif job_employee.payment_type == EmployeePaymentType.PERCENTAGE_PER_JOB.value:
        earning = (job_employee.payment_type_additional_pay * job.price) / 100
    else:
        earning = None

    return earning


def get_job_data(job, category_hierarchy, earning=None, request=None):
    seegregation_object = {}
    status = job.status

    if request:
        user = get_user_from_token(request)
        user_type = user._get_user_type()
        is_employee = (
            user_type == UserTypes.EMPLOYEE.value
            or user_type == UserTypes.SERVICE_PROVIDER.value
        )
        if (
            user_type == UserTypes.CLIENT.value
            and job.status == JobStatus.ESCALATED_TO_COORDINATOR.value
        ):
            status = JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value
        elif (
            user_type == UserTypes.EMPLOYEE.value
            or user_type == UserTypes.SERVICE_PROVIDER.value
        ):
            if job.status == JobStatus.ESCALATED_TO_COORDINATOR.value:
                assigned_employee = next(
                    (
                        emp
                        for emp in job.assigned_employees
                        if emp.employee_id == user.id
                    ),
                    None,
                )
                status = assigned_employee.status
            elif job.status == JobStatus.EMPLOYEE_ARRIVING.value:
                status = "Enroute"

    item_assignments = get_assigned_inventory_of_job(job)
    pending_payment_items = get_pending_payment_inventory_of_job(job)
    pending_assignment_items = get_pending_assignment_inventory_of_job(job)
    used_inventory_item = get_used_inventory_of_job(job)

    seegregation_object["name"] = job.segregation_type.name
    seegregation_object["type"] = job.segregation_type.job_type
    seegregation_object["no_of_employees"] = job.segregation_type.no_of_employees
    seegregation_object["no_of_hours"] = job.segregation_type.no_of_hours
    seegregation_object["skills"] = job.segregation_type.skills.values_list(
        "id", flat=True
    )
    from users.models.service_provider import ServiceProvider

    inventory_prices = get_inventory_price_against_a_job(job)

    for i, job_employee in enumerate(job.assigned_employees):
        employee = job_employee.employee
        if employee._get_user_type() == UserTypes.SERVICE_PROVIDER.value:
            service_provider = ServiceProvider.objects.get(id=employee.id)
            job.assigned_employees[i].employee = service_provider

    job_info = {
        "job_id": job.id,
        "category": category_hierarchy[1] if category_hierarchy else None,
        "subcategory": (category_hierarchy[0] if len(category_hierarchy) > 1 else None),
        "price": job.price if job.price else None,
        "inventory_price": inventory_prices,
        "job_type": seegregation_object,
        "address": job.address,
        "status": status,
        "status_update_time": (
            job.status_updated_at if job.status_updated_at else None
        ),
        "date": job.booking.date if hasattr(job, "booking") else None,
        "start_time": (job.booking.start_time if hasattr(job, "booking") else None),
        "employee_count": job.employees.count(),
        "earnings": (earning if job.status == JobStatus.COMPLETED.value else None),
        "estimated_complete_time": get_job_hours(job),
        "prev_job": job.prev_job.id if job.prev_job else None,
        "employees": [
            {
                "id": employee.employee.id,
                "name": employee.employee.first_name,
                "phone_number": str(employee.employee.phone_number),
                "employee_type": employee.employee._get_user_type(),
                "company_name": (
                    employee.employee.company_name
                    if employee.employee._get_user_type()
                    == UserTypes.SERVICE_PROVIDER.value
                    else None
                ),
                "Count": employee.count,
                "Status": (
                    employee.status
                    if not (
                        is_employee
                        and employee.status == EmployeeJobStatus.EMPLOYEE_ARRIVING.value
                    )
                    else "Enroute"
                ),
                "Cancellation_Reason": employee.cancellation_reason,
            }
            for employee in job.assigned_employees
        ],
        "client_id": job.client.id,
        "client_name": job.client.first_name,
        "client_phone_number": str(job.client.phone_number),
        "no_of_employees": job.no_of_employees,
        "no_of_hours": job.no_of_hours,
        "additional_notes": job.additional_notes,
        "feedback": job.feedback,
        "rating": job.rating,
        "available_inventory": [
            {
                "id": assignment.item_instance.id,
                "item_name": assignment.item_instance.batch.item.name,
                "barcode": assignment.item_instance.batch.batch_number,
                "status": assignment.status,
                "price": assignment.inventory_request.inventory_request_items.get(
                    item=assignment.item_instance.batch.item
                ).sale_price,
            }
            for assignment in item_assignments
        ],
        "pending_payment_inventory": [
            {
                "id": item.item.id,
                "item_name": item.item.name,
                "barcode": item.item.barcode,
                "sale_price": item.sale_price,
            }
            for item in pending_payment_items
        ],
        "pending_assignment_inventory": [
            {
                "id": item.item.id,
                "item_name": item.item.name,
                "barcode": item.item.barcode,
                "sale_price": item.sale_price,
            }
            for item in pending_assignment_items
        ],
    }
    if job.status == JobStatus.COMPLETED.value:
        job_info["used_inventory"] = [
            {
                "id": item.item_instance.id,
                "item_name": item.item_instance.batch.item.name,
                "barcode": item.item_instance.batch.batch_number,
                "sale_price": item.item_instance.batch.item.get_price(),
            }
            for item in used_inventory_item
        ]
    inventory_logs = []

    if user_type == UserTypes.COORDINATOR.value:
        from inventories.models import InventoryRequest, ItemAssignment

        inventory_requests = InventoryRequest.objects.filter(job=job)
        for inventory_request in inventory_requests:
            if inventory_request.status in [
                InventoryRequestStatus.PENDING_PAYMENT.value,
                InventoryRequestStatus.PENDING_ASSIGNMENT.value,
            ]:
                inventory_request_items = (
                    inventory_request.inventory_request_items.all()
                )
                for inventory_request_item in inventory_request_items:

                    for i in range(int(inventory_request_item.quantity)):
                        inventory_item = {
                            "item_id": inventory_request_item.item.id,
                            "item_name": inventory_request_item.item.name,
                            "status": inventory_request_item.status,
                            "barcode": None,
                            "sale_price": inventory_request_item.sale_price,
                            "worker_assigned_id": None,
                            "worker_assigned_name": None,
                        }
                        inventory_logs.append(inventory_item)
            else:
                item_assigned = ItemAssignment.objects.filter(
                    inventory_request=inventory_request
                )
                for item_assignment in item_assigned:
                    inventory_item = {
                        "item_id": item_assignment.item_instance.batch.item.id,
                        "item_name": item_assignment.item_instance.batch.item.name,
                        "status": item_assignment.status,
                        "barcode": item_assignment.item_instance.batch.batch_number,
                        "sale_price": item_assignment.item_instance.batch.item.get_price(),
                        "worker_assigned_id": item_assignment.inventory_request.employee.id,
                        "worker_assigned_name": item_assignment.inventory_request.employee.first_name,
                    }
                    inventory_logs.append(inventory_item)

        job_info["inventory_logs"] = inventory_logs

    return job_info


def filter_jobs_by_segregation_type_and_employees(segregation_type_id, employee_ids):
    jobs = Job.objects.filter(
        segregation_type_id=segregation_type_id, employees__in=employee_ids
    ).distinct()

    return jobs


def get_job_employees_from_employee_id(employee_id):
    return JobEmployee.objects.filter(employee_id=employee_id).select_related("job")


def get_job_employees_from_employee_id_and_status(employee_id, status):
    status_filtered_job_employee = JobEmployee.objects.filter(
        employee=employee_id, status__in=status
    ).select_related("job")
    jobs = [job_employee.job for job_employee in status_filtered_job_employee]
    return jobs


def get_job_with_job_employees_by_id(id):

    job = (
        Job.objects.filter(id=id)
        .prefetch_related(
            Prefetch(
                "jobemployee_set",
                queryset=JobEmployee.objects.filter(
                    status=EmployeeJobStatus.EMPLOYEE_ACCEPTED.value
                ),
                to_attr="job_employees",
            )
        )
        .first()
    )

    if job is None:
        raise Exception(JobResponse.JOB_404_NOT_FOUND)

    if not hasattr(job, "job_employees"):
        job.job_employees = []

    return job


def get_job_count(job, employee):
    return JobEmployee.objects.filter(job=job, employee=employee).first().count


def assign_employees_to_job(
    job,
    prev_job,
    segregation_type_id,
    employees,
    scheduled_time,
    no_of_hours,
    no_of_employees,
):
    from jobs.utils import get_slots_within_range, get_slots_within_range_for_buffer
    from jobs.tasks.worker_assignment_task import (
        append_or_add_employee,
        update_or_remove_employee,
    )

    slots = get_slots_within_range(segregation_type_id, scheduled_time, no_of_hours)

    start_buffer_datetime = scheduled_time + timedelta(hours=int(no_of_hours))
    end_buffer_datetime = start_buffer_datetime + timedelta(minutes=60)

    buffer_slots = get_slots_within_range_for_buffer(
        segregation_type_id=segregation_type_id,
        start_time=start_buffer_datetime,
        end_time=end_buffer_datetime,
    )

    combined_slots = slots | buffer_slots
    is_target_employee = employees[0]._get_user_type() == UserTypes.EMPLOYEE.value
    i = 0
    assigned_employees = {}
    total_assigned_count = 0

    for slot_chunk in combined_slots:
        if is_target_employee:
            for emp in employees[:no_of_employees]:
                if i == 0:
                    append_or_add_employee(job, emp)
                    assigned_employees[emp.id] = assigned_employees.get(emp.id, 0) + 1
                    total_assigned_count += 1
                update_or_remove_employee(slot_chunk, emp)

        else:
            remaining_count = no_of_employees

            for emp in employees:
                emp_id = emp.id
                assign_count = min(get_job_count(prev_job, emp), remaining_count)

                if assign_count > 0:
                    if i == 0:
                        append_or_add_employee(job, emp, assign_count)
                        assigned_employees[emp_id] = (
                            assigned_employees.get(emp_id, 0) + assign_count
                        )
                        total_assigned_count += assign_count

                    update_or_remove_employee(slot_chunk, emp, decrement=assign_count)

                    remaining_count -= assign_count

                if remaining_count == 0:
                    break
        i = i + 1

    job = Job.objects.get(id=job["id"])
    job.status = JobStatus.EMPLOYEE_ACCEPTED.value
    job.save()
    print("Total Employee Assignment", assigned_employees)


def get_valid_segregation_and_categories(job):
    from users.models import Employee

    employees = Employee.objects.filter(jobs=job)

    common_skills = set.intersection(
        *[set(emp.skills.values_list("id", flat=True)) for emp in employees]
    )

    segregation_types = (
        SegregationType.objects.annotate(skill_count=Count("skills"))
        .filter(skills__id__in=common_skills)
        .exclude(~Q(skills__id__in=common_skills))
        .distinct()
    )

    sub_categories = Category.objects.filter(
        SegregationType__in=segregation_types
    ).distinct()
    parent_categories = Category.objects.filter(children__in=sub_categories).distinct()

    return {
        "segregation_types": list(segregation_types.values("id", "name")),
        "sub_categories": list(sub_categories.values("id", "name")),
        "parent_categories": list(parent_categories.values("id", "name")),
    }


def get_employee_jobs_in_date_range(
    employee_id: int,
    date_range: str,
    filterset_class=None,
    request=None,
    filterset_data=None,
):
    if not employee_id or not date_range:
        raise Exception("Both employee_id and date_range are required.")

    job_employees = get_job_employees_from_employee_id(employee_id)
    jobs = get_jobs_against_job_employees(job_employees)
    filtered_jobs = None

    if filterset_class and request:
        filtered_jobs = filterset_class(request.GET, queryset=jobs).qs
    elif filterset_class and filterset_data:
        filtered_jobs = filterset_class(filterset_data, queryset=jobs).qs
    else:
        filtered_jobs = jobs

    return filtered_jobs


def get_job_or_404(job_id):
    try:
        return Job.objects.get(id=job_id)
    except Job.DoesNotExist:
        raise ValidationError("No Job found with this id.")
