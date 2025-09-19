from collections import defaultdict
import json
from datetime import datetime, timezone, timedelta
from django.utils.timezone import now, get_current_timezone
from django.db.models import Prefetch, Count, Q
from django.contrib.contenttypes.models import ContentType
from rest_framework.exceptions import ValidationError

from jobs.enums import (
    JobStatus,
    JobType,
    JobResponse,
    EmployeeJobStatus,
    CancellationReason,
    MediaType,
    InvoiceType,
)
from jobs.constants import (
    CLIENT_VALID_STATUSES,
)

from jobs.enums.adds_on_status import AddsOnStatus
from jobs.enums.adds_on_type import AddsOnType
from jobs.enums.invoice_type import InvoiceType
from jobs.enums.job_category_type import JobCategoryType
from jobs.models import Job, JobEmployee, Category, SegregationType, Media

from notifications.utils import (
    send_silent_notification_to_user,
    push_notification_to_user,
    push_real_time_notification_to_user,
)
from jobs.utils.media_utility import upload_media
from notifications.utils.push_notification_utils import (
    push_notification_to_coordinators,
)
from users.utils.user_utility import get_user_by_id, get_user_from_token
from users.enums import EmployeePaymentType, UserTypes

from inventories.enums.inventory_request_status import InventoryRequestStatus
from inventories.utils import (
    check_item_instance_assigned_to_worker_and_job,
    get_used_inventory_of_job,
    get_unused_inventory_of_job,
    get_item_instance_assigned_to_worker_and_job,
    get_assigned_inventory_of_job,
    get_pending_assignment_inventory_of_job,
    get_pending_payment_inventory_of_job,
    get_inventory_price_against_a_job,
    get_paid_inventory_request_of_job,
)


def get_jobs_by_type(job_sub_category_type_id, active=True):
    """
    Helper function to retrieve jobs based on Segregation type.
    """
    queryset = Job.objects.filter(
        segregation_type__id=job_sub_category_type_id,
        job_category_type=JobCategoryType.SERVICE.value,
    )

    if active:
        queryset = queryset.exclude(
            status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value]
        )

    return queryset.distinct()


def get_jobs_against_sub_category(job_sub_category_type_id, active=True):
    """
    Helper function to retrieve jobs based on Sub Category Type id.
    """
    queryset = Job.objects.filter(
        segregation_type__category__id=job_sub_category_type_id,
        job_category_type=JobCategoryType.SERVICE.value,
    )

    if active:
        queryset = queryset.exclude(
            status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value]
        )

    return queryset.distinct()


def get_jobs_against_category(job_category_type_id, active=True):
    """
    Helper function to retrieve jobs based on Category Type id.
    """

    queryset = Job.objects.filter(
        segregation_type__category__parent_category__id=job_category_type_id,
        job_category_type=JobCategoryType.SERVICE.value,
    )
    if active:
        queryset = queryset.exclude(
            status__in=[JobStatus.COMPLETED.value, JobStatus.CANCELLED.value]
        )
    return queryset.distinct()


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
        Job.objects.filter(
            client=client,
            status__in=CLIENT_VALID_STATUSES,
            job_category_type=JobCategoryType.SERVICE.value,
        )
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


def get_job_employees(job):
    return (
        job.no_of_employees
        if job.segregation_type.job_type == JobType.HOURLY.value
        else job.segregation_type.no_of_employees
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
    user_type = None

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
    employee_id = None
    if user_type in [UserTypes.EMPLOYEE.value, UserTypes.SERVICE_PROVIDER.value]:
        employee_id = user.id

    item_assignments = get_assigned_inventory_of_job(job, employee_id=employee_id)
    job_inventory_requests = get_paid_inventory_request_of_job(job)
    pending_payment_items = get_pending_payment_inventory_of_job(job)
    pending_assignment_items = get_pending_assignment_inventory_of_job(job)
    used_inventory_item = get_used_inventory_of_job(job)

    seegregation_object["name"] = (
        job.segregation_type.name if job.segregation_type else None
    )
    seegregation_object["type"] = (
        job.segregation_type.job_type if job.segregation_type else None
    )
    seegregation_object["no_of_employees"] = (
        job.segregation_type.no_of_employees if job.segregation_type else None
    )
    seegregation_object["no_of_hours"] = (
        job.segregation_type.no_of_hours if job.segregation_type else None
    )
    seegregation_object["skills"] = (
        job.segregation_type.skills.values_list("id", flat=True)
        if job.segregation_type
        else None
    )
    seegregation_object["is_active"] = (
        job.segregation_type.is_active if job.segregation_type else False
    )

    from users.models.service_provider import ServiceProvider
    from jobs.models.media import Media
    from django.contrib.contenttypes.models import ContentType
    from jobs.enums import MediaType

    inventory_prices = get_inventory_price_against_a_job(job)

    for i, job_employee in enumerate(job.assigned_employees):
        employee = job_employee.employee
        if employee._get_user_type() == UserTypes.SERVICE_PROVIDER.value:
            service_provider = ServiceProvider.objects.get(id=employee.id)
            job.assigned_employees[i].employee = service_provider

    content_type = ContentType.objects.get_for_model(job)
    client_feedback_media = Media.objects.filter(
        content_type=content_type,
        object_id=job.id,
        media_type=MediaType.CLIENT_FEEDBACK.value,
    )
    client_attachment_media = Media.objects.filter(
        content_type=content_type,
        object_id=job.id,
        media_type=MediaType.CLIENT_ATTACHMENT.value,
    )
    worker_before_job_media = Media.objects.filter(
        content_type=content_type,
        object_id=job.id,
        media_type=MediaType.WORKER_BEFORE_JOB.value,
    )
    worker_after_job_media = Media.objects.filter(
        content_type=content_type,
        object_id=job.id,
        media_type=MediaType.WORKER_AFTER_JOB.value,
    )
    from jobs.serializers.media_serializer import MediaSerializer

    filtered_employees = job.assigned_employees

    if user_type in [
        UserTypes.CLIENT.value,
        UserTypes.EMPLOYEE.value,
        UserTypes.SERVICE_PROVIDER.value,
    ]:
        allowed_statuses = [
            EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
            EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
            EmployeeJobStatus.IN_PROGRESS.value,
            EmployeeJobStatus.COMPLETED.value,
        ]

        filtered_employees = [
            emp
            for emp in job.assigned_employees
            if emp.status in allowed_statuses
            or (
                emp.status == EmployeeJobStatus.CANCELLED.value
                and user_type == UserTypes.EMPLOYEE.value
                and emp.employee.id == request.user.id
            )
        ]

    job_info = {
        "job_id": job.id,
        "category": category_hierarchy[1] if category_hierarchy else None,
        "subcategory": (category_hierarchy[0] if len(category_hierarchy) > 1 else None),
        "job_category_type": job.job_category_type,
        "price": round(job.price, 2) if job.price else 0.0,
        "tax_percentage": 15.0,
        "inventory_price": round(inventory_prices, 2) if inventory_prices else 0.0,
        "job_type": seegregation_object,
        "address": job.address,
        "latitude": job.latitude,
        "longitude": job.longitude,
        "status": status,
        "status_update_time": (
            job.status_updated_at if job.status_updated_at else None
        ),
        "date": job.booking.date if hasattr(job, "booking") else None,
        "start_time": (job.booking.start_time if hasattr(job, "booking") else None),
        "employee_count": job.employees.count(),
        "earnings": (earning if job.status == JobStatus.COMPLETED.value else 0.0),
        "estimated_completed_hours": (
            job.booking.estimated_completed_hours if hasattr(job, "booking") else None
        ),
        "additional_adds_on_hours": (
            job.additional_adds_on_hours if job.additional_adds_on_hours else 0
        ),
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
                "profile_picture": employee.employee.profile_picture,
                "Count": employee.count,
                "Status": (employee.status),
                "Cancellation_Reason": employee.cancellation_reason,
                "proof_of_arrival": [
                    {
                        "media_url": media["oss_object_key"] if media else None,
                    }
                    for media in MediaSerializer.get_media_by_category(
                        employee, MediaType.DEFAULT.value
                    )
                ],
            }
            for employee in filtered_employees
        ],
        "client_id": job.client.id if job.client else None,
        "client_name": job.client.first_name if job.client else None,
        "client_phone_number": str(job.client.phone_number) if job.client else None,
        "no_of_employees": (
            job.no_of_employees
            if seegregation_object
            and seegregation_object["type"] == JobType.HOURLY.value
            else (seegregation_object["no_of_employees"])
        ),
        "no_of_hours": (
            job.no_of_hours
            if seegregation_object
            and seegregation_object["type"] == JobType.HOURLY.value
            else (seegregation_object["no_of_hours"])
        ),
        "additional_notes": job.additional_notes,
        "detailed_address": job.detailed_address,
        "feedback": job.feedback,
        "client_feedback_media": [
            {
                "media_url": media.oss_object_key if media.oss_object_key else None,
            }
            for media in client_feedback_media
        ],
        "client_attachment_media": [
            {
                "media_url": media.oss_object_key if media.oss_object_key else None,
            }
            for media in client_attachment_media
        ],
        "worker_before_job_media": [
            {
                "media_url": media.oss_object_key if media.oss_object_key else None,
            }
            for media in worker_before_job_media
        ],
        "worker_after_job_media": [
            {
                "media_url": media.oss_object_key if media.oss_object_key else None,
            }
            for media in worker_after_job_media
        ],
        "rating": job.rating,
        "available_inventory": [
            {
                "id": assignment.item_instance.id,
                "item_name": assignment.item_instance.batch.item.name,
                "image": assignment.item_instance.batch.item.image,
                "item_barcode": assignment.item_instance.batch.item.barcode,
                "barcode": assignment.item_instance.batch.batch_number,
                "status": assignment.status,
                "price": round(
                    assignment.inventory_request.inventory_request_items.get(
                        item=assignment.item_instance.batch.item
                    ).sale_price,
                    2,
                ),
            }
            for assignment in item_assignments
        ],
        "inventory_requests": [
            {
                "id": ir.id,
                "inventory_request_items": [
                    {
                        "id": iri.id,
                        "item": iri.item.id,
                        "item_name": iri.item.name,
                        "image": iri.item.image,
                        "item_barcode": iri.item.barcode,
                        "quantity": iri.quantity,
                        "accepted_quantity": iri.accepted_quantity,
                        "sale_price": round(iri.sale_price, 2),
                        "total_amount": round(iri.quantity * iri.sale_price, 2),
                    }
                    for iri in ir.inventory_request_items.all()
                ],
            }
            for ir in job_inventory_requests
        ],
        "pending_payment_inventory": [
            {
                "id": item.item.id,
                "item_name": item.item.name,
                "item_barcode": item.item.barcode,
                "image": item.item.image,
                "sale_price": round(item.sale_price, 2),
                "quantity": item.quantity,
            }
            for item in pending_payment_items
        ],
        "pending_assignment_inventory": [
            {
                "id": item.item.id,
                "item_name": item.item.name,
                "item_barcode": item.item.barcode,
                "image": item.item.image,
                "sale_price": round(item.sale_price, 2) if item.sale_price else 0.0,
                "quantity": item.quantity,
            }
            for item in pending_assignment_items
        ],
        "invoice_id": (
            job.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first().id
            if job.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        ),
        "payment_url": (
            job.invoices.filter(invoice_type=InvoiceType.SERVICE.value)
            .first()
            .payment_url
            if job.invoices.filter(invoice_type=InvoiceType.SERVICE.value).first()
            else None
        ),
    }
    if job.status == JobStatus.COMPLETED.value:
        job_info["used_inventory"] = [
            {
                "id": item.item_instance.id,
                "item_name": item.item_instance.batch.item.name,
                "item_barcode": item.item_instance.batch.item.barcode,
                "image": item.item_instance.batch.item.image,
                "barcode": item.item_instance.batch.batch_number,
                "sale_price": item.item_instance.batch.item.get_price(),
            }
            for item in used_inventory_item
        ]
    inventory_logs = []

    if user_type == UserTypes.COORDINATOR.value or user_type == UserTypes.ADMIN.value:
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
                            "item_barcode": inventory_request_item.item.barcode,
                            "image": inventory_request_item.item.image,
                            "status": inventory_request_item.status,
                            "barcode": None,
                            "sale_price": (
                                round(inventory_request_item.sale_price, 2)
                                if inventory_request_item.sale_price
                                else 0.0
                            ),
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
                        "item_barcode": item_assignment.item_instance.batch.item.barcode,
                        "image": item_assignment.item_instance.batch.item.image,
                        "status": item_assignment.status,
                        "barcode": item_assignment.item_instance.batch.batch_number,
                        "sale_price": item_assignment.item_instance.batch.item.get_price(),
                        "worker_assigned_id": item_assignment.inventory_request.employee.id,
                        "worker_assigned_name": item_assignment.inventory_request.employee.first_name,
                    }
                    inventory_logs.append(inventory_item)

        job_info["inventory_logs"] = inventory_logs

    job_info["adds_on_hours"] = get_adds_on_hours(job)
    job_info["adds_on_services"] = get_adds_on_services(job)
    job_info["adds_on_hours_request"] = get_adds_on_hours_request(job)
    job_info["adds_on_services_request"] = get_adds_on_services_request(job)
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


def handle_client_status_update(job, new_status, cancellation_reason=None):
    """
    Handles the status update for the client.
    """
    if new_status == JobStatus.CANCELLED.value:
        if job.status == JobStatus.EMPLOYEE_ARRIVING.value:
            raise Exception(JobResponse.JOB_400_INVALID_CANCEL_STATUS)
        from .slot_utility import mark_employees_available_in_slots

        if cancellation_reason:

            job.cancellation_reason = cancellation_reason
            job.save(update_fields=["cancellation_reason"])
        job.status = JobStatus.CANCELLED.value
        job.save(update_fields=["status"])
        JobEmployee.objects.filter(job=job).update(
            status=EmployeeJobStatus.CANCELLED.value
        )
        job_employees = JobEmployee.objects.select_related("employee").filter(job=job)

        job_datetime = datetime.combine(job.booking.date, job.booking.start_time)
        job_datetime = job_datetime.replace(tzinfo=now().tzinfo)
        cutoff_time = now() + timedelta(minutes=30)
        if job_datetime >= cutoff_time:
            no_of_hours = get_job_hours(job)
            mark_employees_available_in_slots(job_employees, job_datetime, no_of_hours)


def handle_employee_status_update(
    job,
    user,
    new_status,
    cancellation_reason,
    proof_of_arrival=None,
    proof_of_start=None,
):
    if new_status == JobStatus.IN_PROGRESS.value:

        worker_before = job.worker_before_media.filter(
            media_type=MediaType.WORKER_BEFORE_JOB
        ).all()

        if len(worker_before) == 0 and not proof_of_start:
            raise Exception(JobResponse.JOB_400_INVALID_PROOF_OF_START)

        if (len(worker_before) >= 3 and proof_of_start) or (
            (len(proof_of_start) > 3) or (len(proof_of_start) + len(worker_before)) > 3
        ):
            raise Exception(JobResponse.JOB_400_CREATION_ERROR_MAX_UPLOAD_REACH)
        if proof_of_start:
            upload_media(
                job,
                proof_of_start,
                MediaType.WORKER_BEFORE_JOB.value,
                user,
            )

    if user._get_user_type() == UserTypes.EMPLOYEE.value:
        if new_status == JobStatus.IN_PROGRESS.value:

            jobs = get_job_employees_from_employee_id_and_status(
                employee_id=user.id, status=[JobStatus.IN_PROGRESS.value]
            )

            if job.status == JobStatus.COMPLETED.value and jobs:
                raise Exception(JobResponse.JOB_400_Revert_Complete_STATUS)

            if jobs:
                raise Exception(JobResponse.JOB_400_INVALID_IN_PROGRESS_STATUS)

            job_employee = JobEmployee.objects.get(job=job, employee=user)

            if job_employee.status != JobStatus.EMPLOYEE_ARRIVING.value:

                raise Exception(JobResponse.JOB_400_START_COMMUTE_FIRST)

    if new_status == EmployeeJobStatus.CANCELLED.value:
        job_employee = JobEmployee.objects.select_related("employee").get(
            job=job, employee=user
        )
        from .slot_utility import mark_employees_available_in_slots

        job_datetime = datetime.combine(job.booking.date, job.booking.start_time)
        job_datetime = job_datetime.replace(tzinfo=now().tzinfo)
        cutoff_time = now() + timedelta(minutes=30)

        if cancellation_reason == CancellationReason.NO_SHOW.value:

            if job_employee.status != JobStatus.EMPLOYEE_ARRIVING.value:

                raise Exception(JobResponse.JOB_400_INVALID_EMPLOYEE_CANCEL_Reason)
            if not proof_of_arrival:
                raise Exception(JobResponse.JOB_400_INVALID_PROOF_OF_ARRIVAL)

            job.status = JobStatus.CANCELLED.value
            job_employees = JobEmployee.objects.select_related("employee").filter(
                job=job
            )

            JobEmployee.objects.filter(job=job).update(
                status=EmployeeJobStatus.CANCELLED.value
            )
            content_type = ContentType.objects.get(model="jobemployee")

            for i in proof_of_arrival:
                Media.objects.create(
                    content_type=content_type,
                    object_id=job_employee.id,
                    oss_object_key=i,
                    upload_by=user,
                    metadata={},
                    media_type=MediaType.DEFAULT.value,
                )
            job_employee.save(update_fields=["status", "cancellation_reason"])

            job.save(update_fields=["status"])
            payload = {
                "data_id": str(job.id),
                "type": "job_update",
            }

            for employee in job.employees.all():
                payload["worker_id"] = str(employee.id)
                send_silent_notification_to_user(user=employee, data_payload=payload)
            payload["client_id"] = str(job.client.id)
            send_silent_notification_to_user(user=job.client, data_payload=payload)

            ###-----------POP EMPLOYEE BACK IN SLOTS IF CANCELLED A FUTURE JOB---------------------------

            if job_datetime >= cutoff_time:
                no_of_hours = get_job_hours(job)
                mark_employees_available_in_slots(
                    job_employees, job_datetime, no_of_hours
                )

        else:

            job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
            job.save(update_fields=["status"])
            push_notification_to_coordinators(
                title="Manual Worker Assignment",
                message=f"{user.first_name} canceled the job, Assign worker manually to {job.id} - {job.segregation_type.category.name}",
                type="JOB_CANCELLATION",
                data_id=job.id,
            )

            if job_datetime >= cutoff_time:
                no_of_hours = get_job_hours(job)
                mark_employees_available_in_slots(
                    [job_employee], job_datetime, no_of_hours
                )

        job_employee.status = EmployeeJobStatus.CANCELLED.value
        job_employee.cancellation_reason = cancellation_reason
        job_employee.save(update_fields=["status", "cancellation_reason"])

        return

    JobEmployee.objects.filter(job=job, employee=user).update(status=new_status)


def handle_job_completion(job, user, new_status, request, proof_of_completion=None):
    """
    Handle the completion of a job by updating the status of inventory items and job status.

    Args:
        job (Job): The job object being completed.
        user (User): The user who is completing the job.
        new_status (str): The new status to be set for the job.
        request (Request): The request object containing additional data.

    Raises:
        Exception: If an item instance is not assigned to the user.
    """
    used_inventory = request.data.get("used_inventory")
    from inventories.models import ItemAssignment, ItemInstance
    from inventories.enums import ItemStatus, ItemAssignmentStatus

    if used_inventory:

        used_inventory_list = json.loads(used_inventory)
        for item_id in used_inventory_list:
            item_instance = ItemInstance.objects.get(id=int(item_id))
            # Check if the item instance is assigned to the worker and job
            is_assigned = check_item_instance_assigned_to_worker_and_job(
                item_instance, job, user
            )

            if not is_assigned:
                raise Exception(f"{item_instance.id} is not assigned to you")

            # Update item instance status to 'USED'
            item_instance.status = ItemStatus.USED.value
            item_instance.save()

            # Update item assignment status to 'USED'
            assignment = ItemAssignment.objects.get(item_instance=item_instance)
            assignment.status = ItemAssignmentStatus.USED.value
            assignment.save()

    # Check job completion or cancellation status

    users = []
    if (
        job.status == JobStatus.COMPLETED.value
        or job.status == JobStatus.CANCELLED.value
        or job.status == JobStatus.ESCALATED_TO_COORDINATOR.value
    ):
        if user._get_user_type() in [
            UserTypes.EMPLOYEE.value,
            UserTypes.SERVICE_PROVIDER.value,
        ]:
            if new_status == EmployeeJobStatus.COMPLETED.value:
                worker_after = job.worker_after_media.filter(
                    media_type=MediaType.WORKER_AFTER_JOB
                ).all()

                if len(worker_after) == 0 and not proof_of_completion:
                    raise Exception(JobResponse.JOB_400_INVALID_PROOF_OF_Completion)

                if (len(worker_after) >= 3 and proof_of_completion) or (
                    (len(proof_of_completion) > 3)
                    or (len(proof_of_completion) + len(worker_after)) > 3
                ):
                    raise Exception(JobResponse.JOB_400_CREATION_ERROR_MAX_UPLOAD_REACH)
                if proof_of_completion:
                    upload_media(
                        job,
                        proof_of_completion,
                        MediaType.WORKER_AFTER_JOB.value,
                        user,
                    )

            employee_job = JobEmployee.objects.filter(job=job, employee=user).first()
            if (
                employee_job.status == EmployeeJobStatus.CANCELLED.value
                or employee_job.status == EmployeeJobStatus.COMPLETED.value
            ):
                users.append(user)

        elif (
            user._get_user_type() == UserTypes.CLIENT.value
            or user._get_user_type() == UserTypes.COORDINATOR.value
        ):
            users = job.employees.all()

        other_items = get_item_instance_assigned_to_worker_and_job(job, users)

        for item in other_items:
            item.status = ItemAssignmentStatus.UNUSED.value
            item.save()

    if job.status == JobStatus.COMPLETED.value:

        job.booking.end_time = datetime.today().now()
        job.booking.save()
        push_notification_to_user(
            user=user,
            title="Job is Completed",
            message=f"The  {job.id} -  {job.segregation_type.category.name } job is completed",
            type="JOB_COMPLETED",
            data_id=job.id,
        )
        push_notification_to_user(
            user=user,
            title="Return Unused Inventory",
            message=f" Please return unused inventory for {job.id}-{job.segregation_type.category.name} job.",
            type="RETURN_UNUSED_INVENTORY",
            data_id=job.id,
        )

    elif job.status == JobStatus.CANCELLED.value:
        push_notification_to_coordinators(
            title="Job Cancelled",
            message=f"{job.id} - {job.segregation_type.category.name} job has been cancelled by the {user.first_name}.",
            type="JOB_CANCELLATION",
            data_id=job.id,
        )
        push_real_time_notification_to_user(
            user=user,
            title="Job Cancelled",
            body=f"{job.id},{job.segregation_type.category.name} job was canceled.",
            type="JOB_CANCELLATION",
            data_id=job.id,
        )
        if user._get_user_type() in [
            UserTypes.WORKER.value,
            UserTypes.SERVICE_PROVIDER.value,
        ]:
            push_real_time_notification_to_user(
                user=job.client,
                title="Job Cancelled",
                body=f"{job.segregation_type.category.name} is cancelled.",
                type="JOB_CANCELLATION",
                data_id=job.id,
            )


def validate_status_update_payload(status, data):
    if not status:
        raise Exception("`status` is a required field.")

    allowed_fields = {"status"}

    if status == JobStatus.COMPLETED.value:

        allowed_fields.update(["proof_of_completion", "used_inventory"])
        extra_fields = set(data.keys()) - allowed_fields
        if extra_fields:
            raise Exception(
                f"Only 'proof_of_completion' and 'used_inventory' are allowed with status COMPLETED. Found: {extra_fields}"
            )

    elif status == EmployeeJobStatus.CANCELLED.value:

        cancellation_reason = data.get("cancellation_reason", NotImplemented)
        proof_of_arrival = data.getlist("proof_of_arrival", [])
        allowed_fields.update(["cancellation_reason", "proof_of_arrival"])
        extra_fields = set(data.keys()) - allowed_fields

        if extra_fields:
            raise Exception(
                f"Only 'cancellation_reason' and 'proof_of_arrival' are allowed with status CANCELLED. Found: {extra_fields}"
            )

        if proof_of_arrival and cancellation_reason != CancellationReason.NO_SHOW.value:
            raise Exception(
                "`proof_of_arrival` is only allowed if cancellation reason is NO_SHOW."
            )

    elif status == JobStatus.IN_PROGRESS.value:

        allowed_fields.update(["proof_of_start"])
        extra_fields = set(data.keys()) - allowed_fields
        if extra_fields:
            raise Exception(
                f"Only 'proof_of_start'is allowed with status In Progress. Found: {extra_fields}"
            )
        pass


def send_notification_to_client_on_job_status_update(job, user, new_status):
    payload = {
        "data_id": str(job.id),
        "type": "job_update",
    }

    for employee in job.employees.all():
        payload["worker_id"] = str(employee.id)
        send_silent_notification_to_user(user=employee, data_payload=payload)
    payload["client_id"] = str(job.client.id)
    send_silent_notification_to_user(user=job.client, data_payload=payload)
    title = None
    message = None
    type = None
    if new_status == EmployeeJobStatus.EMPLOYEE_ARRIVING.value:
        title = "Worker On the Way"
        message = "The worker is en-route to your location."
        type = "WORKER_ARRIVING"
    elif new_status == EmployeeJobStatus.IN_PROGRESS.value:
        title = "Worker Started the Job"
        message = f"The worker has started the {job.id} - {job.segregation_type.category.name} job."
        type = "WORKER_STARTED_JOB"
        push_real_time_notification_to_user(
            job.client,
            title="Job In Progress",
            body=f"Worker started {job.segregation_type.category.name} Job",
            type=type,
            data_id=job.id,
        )

    elif new_status == EmployeeJobStatus.COMPLETED.value:
        title = "Worker Completed the Job"
        message = (
            f"The {job.id} - {job.segregation_type.category.name} job is completed."
        )
        type = "WORKER_COMPLETED_JOB"
        push_real_time_notification_to_user(
            job.client,
            title="Job Completed",
            body=f"{job.segregation_type.category.name} Job has been completed.",
            type=type,
            data_id=job.id,
        )
    if title is None or message is None or type is None:
        return
    push_notification_to_user(job.client, title, message, type=type, data_id=job.id)


def get_adds_on_hours_request(obj):
    add_on_hour = obj.add_on_services.filter(
        adds_on_type=AddsOnType.HOURS.value,
        status__in=[AddsOnStatus.PENDING_PAYMENT.value],
    ).first()
    if add_on_hour:
        invoice = add_on_hour.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_HOURS.value
        ).first()
        return {
            "id": add_on_hour.id,
            "hours": add_on_hour.no_of_hours if add_on_hour else 0,
            "invoice_id": invoice.id if invoice else None,
            "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            "created_at": add_on_hour.created_at,
        }
    return {}


def get_adds_on_services_request(obj):
    add_on_service = obj.add_on_services.filter(
        adds_on_type=AddsOnType.SERVICES.value,
        status__in=[AddsOnStatus.PENDING_PAYMENT.value],
    ).first()
    from jobs.serializers.seggregationn_type_serializer import (
        SegregationTypeBasicSerializer,
    )

    if add_on_service:
        invoice = add_on_service.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
        ).first()
        return {
            "id": add_on_service.id,
            "segregation_type": (
                SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                if add_on_service
                else None
            ),
            "invoice_id": invoice.id if invoice else None,
            "no_of_hours": (
                add_on_service.no_of_hours
                if add_on_service
                and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                else add_on_service.segregation_type.no_of_hours
            ),
            "no_of_employees": (
                add_on_service.no_of_employees
                if add_on_service
                and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                else add_on_service.segregation_type.no_of_employees
            ),
            "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            "created_at": add_on_service.created_at,
        }
    return {}


def get_adds_on_hours(obj):
    add_on_hour = obj.add_on_services.filter(
        adds_on_type=AddsOnType.HOURS.value, status__in=[AddsOnStatus.PAID.value]
    ).first()
    if add_on_hour:
        invoice = add_on_hour.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_HOURS.value
        ).first()
        return {
            "id": add_on_hour.id,
            "hours": add_on_hour.no_of_hours if add_on_hour else 0,
            "invoice_id": invoice.id if invoice else None,
            "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            "created_at": add_on_hour.created_at,
        }
    return {}


def get_adds_on_services(obj):
    add_on_service = obj.add_on_services.filter(
        adds_on_type=AddsOnType.SERVICES.value, status__in=[AddsOnStatus.PAID.value]
    ).first()
    from jobs.serializers.seggregationn_type_serializer import (
        SegregationTypeBasicSerializer,
    )

    if add_on_service:
        invoice = add_on_service.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
        ).first()
        return {
            "id": add_on_service.id,
            "segregation_type": (
                SegregationTypeBasicSerializer(add_on_service.segregation_type).data
                if add_on_service
                else None
            ),
            "invoice_id": invoice.id if invoice else None,
            "no_of_hours": (
                add_on_service.no_of_hours
                if add_on_service
                and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                else add_on_service.segregation_type.no_of_hours
            ),
            "no_of_employees": (
                add_on_service.no_of_employees
                if add_on_service
                and add_on_service.segregation_type.job_type == JobType.HOURLY.value
                else add_on_service.segregation_type.no_of_employees
            ),
            "service_price": round(invoice.service_price, 2) if invoice else 0.0,
            "created_at": add_on_service.created_at,
        }
    return {}


def get_recommended_subcategories(client_id, limit=10):

    client_jobs = get_client_jobs(client_id)
    days_ago = now() - timedelta(days=180)
    completed_jobs = (
        client_jobs.filter(
            created_at__gte=days_ago,
            segregation_type__isnull=False,
            segregation_type__category__is_active=True,
            segregation_type__is_active=True,
        )
        .exclude(
            Q(status=JobStatus.FAILED.value)
            | Q(status=JobStatus.CANCELLED.value)
            | Q(status=JobStatus.PENDING_PAYMENT.value)
        )
        .select_related("segregation_type", "segregation_type__category")
    )

    if not completed_jobs.exists():
        return None

    subcategory_stats = defaultdict(
        lambda: {
            "count": 0,
            "last_booked": None,
            "subcategory": None,
        }
    )
    print(subcategory_stats)

    for job in completed_jobs:
        subcategory = job.segregation_type.category
        key = subcategory.id
        stats = subcategory_stats[key]
        stats["count"] += 1
        stats["subcategory"] = subcategory

        job_date = job.updated_at or job.created_at
        if not stats["last_booked"] or job_date > stats["last_booked"]:
            stats["last_booked"] = job_date

    sorted_subcategories = sorted(
        subcategory_stats.items(),
        key=lambda x: (
            -x[1]["count"],
            x[1]["last_booked"] or datetime.min.replace(tzinfo=get_current_timezone()),
        ),
    )[:limit]

    category_instances = [stats["subcategory"] for _, stats in sorted_subcategories]

    return {"data": category_instances}


def get_charge_id(invoice_qs, invoice_type=None):
    if invoice_type:
        invoice_qs = invoice_qs.filter(invoice_type=invoice_type)
    invoice = invoice_qs.first()
    return (
        invoice.payments.first().charge_id
        if invoice and invoice.payments.exists()
        else None
    )


def get_job_data_for_refund(job):
    category_hierarchy = get_category_hierarchy(job)
    used_inventory_items = get_used_inventory_of_job(job)
    unused_inventory_items = get_unused_inventory_of_job(job)

    additional_hours = {}
    add_on_hour = job.add_on_services.filter(
        adds_on_type=AddsOnType.HOURS.value,
        status=AddsOnStatus.PAID.value,
    ).first()

    if add_on_hour:
        invoice = add_on_hour.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_HOURS.value
        ).first()

        additional_hours = {
            "job_adds_on_request": add_on_hour.id,
            "hours": add_on_hour.no_of_hours,
            "original_amount": round(invoice.service_price, 2) if invoice else 0.0,
            "charge_id": (
                invoice.payments.first().charge_id
                if invoice and invoice.payments.exists()
                else None
            ),
        }

    additional_services = {}
    add_on_service = job.add_on_services.filter(
        adds_on_type=AddsOnType.SERVICES.value,
        status=AddsOnStatus.PAID.value,
    ).first()

    if add_on_service:
        invoice = add_on_service.add_on_invoice.filter(
            invoice_type=InvoiceType.ADDITIONAL_SERVICE.value
        ).first()

        additional_services = {
            "job_adds_on_request": add_on_service.id,
            "category": (
                add_on_service.segregation_type.category.parent_category.name
                if add_on_service.segregation_type
                and add_on_service.segregation_type.category
                and add_on_service.segregation_type.category.parent_category
                else None
            ),
            "subcategory": (
                add_on_service.segregation_type.category.name
                if add_on_service.segregation_type
                and add_on_service.segregation_type.category
                else None
            ),
            "segregation_type_name": (
                add_on_service.segregation_type.name
                if add_on_service.segregation_type
                else None
            ),
            "original_amount": round(invoice.service_price, 2) if invoice else 0.0,
            "charge_id": (
                invoice.payments.first().charge_id
                if invoice and invoice.payments.exists()
                else None
            ),
        }

    job_info = {
        "job_id": job.id,
        "category": category_hierarchy[1] if category_hierarchy else None,
        "subcategory": (category_hierarchy[0] if len(category_hierarchy) > 1 else None),
        "job_category_type": job.job_category_type,
        "segregation_type_name": (
            job.segregation_type.name if job.segregation_type else None
        ),
        "original": round(job.price, 2) if job.price else 0.0,
        "tax_percentage": 15.0,
        "status": job.status,
        "charge_id": get_charge_id(
            job.invoices, invoice_type=InvoiceType.SERVICE.value
        ),
        "used_inventory_items": [
            {
                "item_assignment": item.id,
                "item_name": item.item_instance.batch.item.name,
                "item_barcode": item.item_instance.batch.item.barcode,
                "barcode": item.item_instance.batch.batch_number,
                "original_amount": item.item_instance.batch.item.get_price(),
                "charge_id": get_charge_id(
                    item.inventory_request.inventory_invoice,
                    invoice_type=InvoiceType.INVENTORY.value,
                ),
                "inventory_request": item.inventory_request.id,
            }
            for item in used_inventory_items
        ],
        "unused_inventory_items": [
            {
                "item_assignment": item.id,
                "item_name": item.item_instance.batch.item.name,
                "item_barcode": item.item_instance.batch.item.barcode,
                "barcode": item.item_instance.batch.batch_number,
                "original_amount": item.item_instance.batch.item.get_price(),
                "charge_id": get_charge_id(
                    item.inventory_request.inventory_invoice,
                    invoice_type=InvoiceType.INVENTORY.value,
                ),
                "inventory_request": item.inventory_request.id,
            }
            for item in unused_inventory_items
        ],
        "additional_hours": additional_hours,
        "additional_services": additional_services,
    }

    return job_info
