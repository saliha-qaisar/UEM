from datetime import datetime, timedelta

from django.db.models import Prefetch, Sum
from django.db import transaction
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from django.utils.timezone import now
import logging

from rest_framework.exceptions import ValidationError
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser

from rest_framework.permissions import IsAuthenticated
from rest_framework import status, filters

from inventories.models import item
from inventories.utils.low_stock_utils import notify_low_stock_on_change
from jobs.models import Job, JobEmployee, Invoice
from jobs.tasks.worker_assignment_task import (
    update_or_remove_employee_slots,
    pre_expiry_job_checkup_task,
    worker_assignment_task,
    update_or_add_employee_slots,
)
from jobs.serializers import (
    JobSerializer,
    JobInvoiceSerializer,
    BookingSerializer,
    JobEmployeeBasicSerializer,
)
from jobs.utils import (
    get_jobs_by_type,
    get_jobs_against_sub_category,
    get_jobs_against_category,
    get_segregation_type_or_404,
    check_slots_availability,
    convert_epoch_to_datetime,
    get_category_hierarchy,
    get_client_jobs,
    parse_nested_querydict,
    get_jobs_against_job_employees,
    get_employee_earning_against_job,
    get_job_data,
    get_job_employees_from_employee_id,
    get_job_with_job_employees_by_id,
    get_all_available_slots_with_spillage_against_date,
    get_employee_jobs_in_date_range,
    handle_client_status_update,
    handle_employee_status_update,
    handle_job_completion,
    get_job_employees,
    get_job_hours,
    validate_request_keys,
    upload_media,
    validate_status_update_payload,
    send_notification_to_client_on_job_status_update,
    get_job_or_404,
    get_job_data_for_refund,
    job_completion_refund_task,
    job_cancellation_refund_task,
)

from jobs.enums import (
    JobType,
    JobStatus,
    JobResponse,
    EmployeeJobStatus,
    CancellationReason,
    MediaType,
    JobCategoryType,
)
from jobs.filter_sets import JobFilter, EmployeeJobFilter, ServiceProviderSearchFilter
from jobs.permissions import (
    IsAdminOrCoordinatorOrClientItself,
    CanViewOrFilterClientJobs,
    CanViewEmployeeJobs,
    CanUpdateJobStatus,
    CanUpdateFeedback,
)
from jobs.constants import (
    CLIENT_JOB_PRIVATE_ACTION,
    EMPLOYEE_JOB_PRIVATE_ACTION,
    CLIENT_VALID_STATUSES,
    EMPLOYEE_VALID_STATUSES,
    COORDINATOR_JOB_PRIVATE_ACTION,
    TAX_PERCENTAGE,
)

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.availed_leave_permissions import IsAdminOrWorkerHimself
from users.permissions.is_employee import IsEmployee
from users.permissions.user_permission import Modules
from users.utils import (
    format_serializer_errors,
    get_employee_or_service_provider,
)
from users.enums import GeneralActions, UserTypes, UserStatus
from users.permissions import IsAdminOrSuperAdmin, IsEmployee
from users.utils.public_holiday_utils import check_holiday
from users.utils.serializers_utility import clean_error_message
from users.utils.user_utility import get_user_from_token
from users.pagination import CustomPagination
from users.models import Employee, Coordinator

from inventories.utils import get_active_inventory_requests_of_job

from notifications.models import Notification
from notifications.utils import (
    send_silent_notification_to_user,
    push_notification_to_user,
    push_real_time_notification_to_user,
)

logger = logging.getLogger(__name__)


@require_module_access(Modules.JOB)
class JobViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Job.objects.filter(job_category_type=JobCategoryType.SERVICE.value)
    serializer_class = JobSerializer
    parser_classes = (
        MultiPartParser,
        FormParser,
    )
    filter_backends = [
        ServiceProviderSearchFilter,
        DjangoFilterBackend,
        filters.OrderingFilter,
    ]
    filterset_class = JobFilter
    pagination_class = CustomPagination
    search_fields = []
    skip_module_access_actions = ["employee_jobs_in_time_range"]

    def get_permissions(self):
        if self.action in [GeneralActions.CREATE]:
            return [IsAuthenticated(), IsAdminOrCoordinatorOrClientItself()]
        if self.action in [
            GeneralActions.Retrieve,
            GeneralActions.List,
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.UPDATE,
            COORDINATOR_JOB_PRIVATE_ACTION,
        ]:
            return [IsAuthenticated(), IsAdminOrSuperAdmin()]
        if self.action in CLIENT_JOB_PRIVATE_ACTION:
            return [IsAuthenticated(), CanViewOrFilterClientJobs()]
        if self.action in EMPLOYEE_JOB_PRIVATE_ACTION:
            return [IsAuthenticated(), CanViewEmployeeJobs()]
        if self.action in ["accept", "reject"]:
            return [IsAuthenticated(), IsEmployee()]

        return super().get_permissions()

    def _get_prefetched_job(self, pk):
        return get_object_or_404(
            self.get_queryset()
            .select_related("segregation_type", "segregation_type__category", "booking")
            .prefetch_related(
                Prefetch(
                    "jobemployee_set",
                    queryset=JobEmployee.objects.select_related("employee"),
                    to_attr="assigned_employees",
                )
            ),
            pk=pk,
        )

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    data = request.POST.copy()
                    scheduled_time = None
                    client_attachment_media = data.getlist(
                        "client_attachment_media", []
                    )

                    if len(client_attachment_media) > 3:
                        raise Exception(
                            JobResponse.JOB_400_CREATION_ERROR_MAX_UPLOAD_REACH
                        )

                    if data.get("employees", None):
                        data.pop("employees")

                    if data.get("status", None):
                        data.pop("status")

                    segregation_type_id = data.get("segregation_type")
                    timestamp_ms = data.get("scheduled_time")

                    scheduled_time = convert_epoch_to_datetime(str(timestamp_ms))

                    if scheduled_time < datetime.now():
                        raise Exception(JobResponse.JOB_400_INVALID_SCHEDULE_TIME)
                    if check_holiday(scheduled_time.date()):
                        raise ValidationError(
                            "Job can not be scheduled on Public Holiday"
                        )

                    data.pop("scheduled_time", None)
                    data["scheduled_time"] = scheduled_time

                    segregation_type = get_segregation_type_or_404(segregation_type_id)

                    job_type = segregation_type.job_type

                    if job_type == JobType.FIXED.value:
                        no_of_hours = segregation_type.no_of_hours
                        no_of_employees = segregation_type.no_of_employees
                        check_slots = check_slots_availability(
                            segregation_type_id,
                            scheduled_time,
                            no_of_hours,
                            no_of_employees,
                        )

                        if not check_slots:
                            raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

                        data["price"] = segregation_type.price_per_unit.first().price

                    else:
                        no_of_hours = data.get("no_of_hours")
                        no_of_employees = data.get("no_of_employees")

                        if not no_of_hours or not no_of_employees:
                            raise Exception(
                                JobResponse.JOB_400_HOURS_AND_EMPLOYEES_REQUIRED
                            )

                        check_slots = check_slots_availability(
                            segregation_type_id,
                            scheduled_time,
                            no_of_hours,
                            no_of_employees,
                        )

                        if not check_slots:
                            raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

                        data["price"] = (
                            int(no_of_hours)
                            * int(no_of_employees)
                            * segregation_type.price_per_unit.first().price
                        )
                    data["status"] = JobStatus.PENDING_PAYMENT.value

                    serializer = self.get_serializer(data=data)

                    if serializer.is_valid():
                        job = serializer.save()
                        user = get_user_from_token(request)
                        hours = get_job_hours(job)

                        booking_data = {
                            "job": job.id,
                            "scheduled_time": scheduled_time.time(),
                            "start_time": scheduled_time.time(),
                            "date": scheduled_time.date(),
                            "estimated_completed_hours": hours,
                        }
                        booking_serializer = BookingSerializer(data=booking_data)

                        if booking_serializer.is_valid():
                            booking_serializer.save()
                        else:

                            raise ValidationError(
                                format_serializer_errors(serializer=booking_serializer)
                            )
                        tax = (job.price * TAX_PERCENTAGE) / 100
                        total_amount = job.price + tax
                        invoice = {
                            "job": job.id,
                            "service_price": job.price,
                            "total_amount": total_amount,
                        }
                        invoice_serializer = JobInvoiceSerializer(data=invoice)

                        if invoice_serializer.is_valid():
                            invoice_serializer.save()
                        else:
                            raise ValidationError(
                                format_serializer_errors(serializer=invoice_serializer)
                            )

                        if len(client_attachment_media) >= 1:
                            upload_media(
                                job,
                                client_attachment_media,
                                MediaType.CLIENT_ATTACHMENT.value,
                                user,
                            )

                        payload = {
                            "data_id": str(job.id),
                            "type": "job_update",
                        }
                        push_notification_to_user(
                            user=job.client,
                            title="Pending Payment",
                            message=f"Please complete the payment process for {job.segregation_type.category.name} job.",
                            type="JOB_PAID",
                            data_id=job.id,
                        )
                        send_silent_notification_to_user(
                            user=job.client, data_payload=payload
                        )
                        push_real_time_notification_to_user(
                            user=job.client,
                            title="Pending Payment",
                            body=f"Please complete the payment process for {job.segregation_type.category.name} job.",
                            type="JOB_PAID",
                            data_id=job.id,
                        )
                        # transaction.on_commit(post_commit_actions)

                        return Response(
                            {
                                "details": JobResponse.JOB_201_CREATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_201_CREATED,
                        )

                    raise ValidationError(
                        format_serializer_errors(serializer=serializer)
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{JobResponse.JOB_400_CREATION_ERROR} {err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_CREATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        job = self.get_object()
        try:
            with transaction.atomic():
                try:
                    data = request.POST.copy()
                    data = parse_nested_querydict(data)
                    segregation_type_id = data.get("segregation_type")
                    timestamp_ms = data.get("scheduled_time")

                    scheduled_time = convert_epoch_to_datetime(str(timestamp_ms))

                    data.pop("scheduled_time", None)
                    data["scheduled_time"] = scheduled_time

                    segregation_type = get_segregation_type_or_404(segregation_type_id)
                    job_type = segregation_type.job_type

                    if job_type == JobType.FIXED.value:
                        no_of_hours = segregation_type.no_of_hours
                        no_of_employees = segregation_type.no_of_employees

                        if (
                            data.get("employees")
                            and len(data.get("employees")) > no_of_employees
                        ):
                            raise Exception(JobResponse.JOB_400_INVALID_EMPLOYEES)

                        check_slots = check_slots_availability(
                            segregation_type_id,
                            scheduled_time,
                            no_of_hours,
                            no_of_employees,
                        )

                        if not check_slots:
                            raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

                        data["price"] = segregation_type.price_per_unit.first().price

                    else:
                        no_of_hours = data.get("no_of_hours")
                        no_of_employees = data.get("no_of_employees")

                        if (
                            data.get("employees")
                            and len(data.get("employees")) > no_of_employees
                        ):
                            raise Exception(JobResponse.JOB_400_INVALID_EMPLOYEES)

                        if not no_of_hours or not no_of_employees:
                            raise Exception(
                                JobResponse.JOB_400_HOURS_AND_EMPLOYEES_REQUIRED
                            )

                        check_slots = check_slots_availability(
                            segregation_type_id,
                            scheduled_time,
                            no_of_hours,
                            no_of_employees,
                        )

                        if not check_slots:
                            raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

                        data["price"] = (
                            int(no_of_hours)
                            * int(no_of_employees)
                            * segregation_type.price_per_unit.first().price
                        )

                    serializer = self.get_serializer(job, data=data, partial=False)

                    if serializer.is_valid():
                        job = serializer.save()
                        job.booking.scheduled_time = scheduled_time.time()
                        job.booking.start_time = scheduled_time.time()
                        job.booking.date = scheduled_time.date()
                        job.booking.save()

                        return Response(
                            {
                                "details": JobResponse.JOB_200_UPDATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )

                    raise ValidationError(
                        format_serializer_errors(serializer=serializer)
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{JobResponse.JOB_400_UPDATION_ERROR} {err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_UPDATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        """Partially update a job record (PATCH)"""
        job = self.get_object()
        try:
            with transaction.atomic():
                try:
                    data = request.POST.copy()
                    data = parse_nested_querydict(data)

                    if (
                        data.get("segregation_type", None)
                        or data.get("scheduled_time", None)
                        or data.get("no_of_hours", None)
                        or data.get("no_of_employees", None)
                    ):
                        segregation_type_id = data.get(
                            "segregation_type", job.segregation_type.id
                        )

                        if data.get("scheduled_time", None):
                            timestamp_ms = data.get("scheduled_time", None)
                            scheduled_time = convert_epoch_to_datetime(
                                str(timestamp_ms)
                            )
                        else:
                            scheduled_time = datetime.combine(
                                job.booking.date, job.booking.start_time
                            )

                        data.pop("scheduled_time", None)
                        data["scheduled_time"] = scheduled_time

                        segregation_type = get_segregation_type_or_404(
                            segregation_type_id
                        )
                        job_type = segregation_type.job_type

                        if job_type == JobType.FIXED.value:
                            no_of_hours = segregation_type.no_of_hours
                            no_of_employees = segregation_type.no_of_employees

                            if (
                                data.get("employees")
                                and len(data.get("employees")) > no_of_employees
                            ):
                                raise Exception(JobResponse.JOB_400_INVALID_EMPLOYEES)

                            check_slots = check_slots_availability(
                                segregation_type_id,
                                scheduled_time,
                                no_of_hours,
                                no_of_employees,
                            )

                            if not check_slots:
                                raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

                            data["price"] = (
                                segregation_type.price_per_unit.first().price
                            )

                        else:
                            no_of_hours = data.get("no_of_hours", job.no_of_hours)
                            no_of_employees = data.get(
                                "no_of_employees", job.no_of_employees
                            )

                            if (
                                data.get("employees")
                                and len(data.get("employees")) > no_of_employees
                            ):
                                raise Exception(JobResponse.JOB_400_INVALID_EMPLOYEES)

                            if not no_of_hours or not no_of_employees:
                                raise Exception(
                                    JobResponse.JOB_400_HOURS_AND_EMPLOYEES_REQUIRED
                                )

                            check_slots = check_slots_availability(
                                segregation_type_id,
                                scheduled_time,
                                no_of_hours,
                                no_of_employees,
                            )

                            if not check_slots:
                                raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

                            data["price"] = (
                                int(no_of_hours)
                                * int(no_of_employees)
                                * segregation_type.price_per_unit.first().price
                            )

                    serializer = self.get_serializer(job, data=data, partial=True)

                    if serializer.is_valid():
                        job = serializer.save()

                        if data.get("scheduled_time", None):
                            job.booking.scheduled_time = scheduled_time.time()
                            job.booking.start_time = scheduled_time.time()
                            job.booking.date = scheduled_time.date()
                            job.booking.save()

                        return Response(
                            {
                                "details": JobResponse.JOB_200_UPDATION_PARTIALLY,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )

                    raise ValidationError(
                        format_serializer_errors(serializer=serializer)
                    )
                except Exception as e:
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{JobResponse.JOB_400_PARTIAL_UPDATION_ERROR} {err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_PARTIAL_UPDATION_ERROR} {str(e)}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def list(self, request, *args, **kwargs):
        try:
            jobs = self.filter_queryset(
                self.get_queryset()
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related(
                    Prefetch(
                        "jobemployee_set",
                        queryset=JobEmployee.objects.select_related("employee"),
                        to_attr="assigned_employees",
                    )
                ),
            )

            job_data = []
            page = self.paginate_queryset(jobs)

            if page is not None:
                job_data = [
                    get_job_data(job, get_category_hierarchy(job), request=request)
                    for job in page
                ]
                return self.get_paginated_response(job_data)

            job_data = [
                get_job_data(job, get_category_hierarchy(job), request=request)
                for job in jobs
            ]

            return Response({"results": job_data})
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    def retrieve(self, request, pk=None, *args, **kwargs):
        try:
            job = get_object_or_404(
                self.get_queryset()
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related(
                    Prefetch(
                        "jobemployee_set",
                        queryset=JobEmployee.objects.select_related("employee"),
                        to_attr="assigned_employees",
                    )
                ),
                pk=pk,
            )
            category_hierarchy = get_category_hierarchy(job)
            job_info = get_job_data(job, category_hierarchy, request=request)

            return Response({"results": job_info})
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-jobs-against-type")
    def get_jobs_against_type(self, request):
        try:

            job_sub_category_type_id = request.query_params.get(
                "job_sub_category_type_id"
            )
            jobs = get_jobs_by_type(job_sub_category_type_id)

            return Response(
                {"data": JobSerializer(instance=jobs, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))

            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-jobs-against-sub-category")
    def get_jobs_against_sub_category(self, request):
        try:

            job_sub_category_type_id = request.query_params.get("job_sub_category_id")
            jobs = get_jobs_against_sub_category(job_sub_category_type_id)

            return Response(
                {"data": JobSerializer(instance=jobs, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-jobs-against-category")
    def get_jobs_against_category(self, request):
        try:

            job_category_type_id = request.query_params.get("job_category_id")
            jobs = get_jobs_against_category(job_category_type_id)

            return Response(
                {"data": JobSerializer(instance=jobs, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="client-jobs")
    def client_jobs(self, request):
        try:
            jobs = get_client_jobs(request.query_params.get("client_id"))
            filtered_jobs = self.filter_queryset(jobs)

            job_data = []
            page = self.paginate_queryset(filtered_jobs)
            if page is not None:
                job_data = [
                    get_job_data(job, get_category_hierarchy(job), request=request)
                    for job in page
                ]
                return self.get_paginated_response(job_data)

            # If pagination is not applied
            job_data = [
                get_job_data(job, get_category_hierarchy(job), request=request)
                for job in filtered_jobs
            ]

            return Response({"results": job_data})
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["get"], url_path="client-job")
    def client_job(self, request, pk=None):
        try:
            job = get_object_or_404(
                self.get_queryset()
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related(
                    Prefetch(
                        "jobemployee_set",
                        queryset=JobEmployee.objects.select_related("employee"),
                        to_attr="assigned_employees",
                    )
                ),
                pk=pk,
            )

            if job.status not in CLIENT_VALID_STATUSES:
                return Response({"results": {}})

            category_hierarchy = get_category_hierarchy(job)
            job_info = get_job_data(job, category_hierarchy, request=request)

            return Response({"results": job_info})
        except Exception as e:

            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["get"], url_path="employee-job")
    def employee_job(self, request, pk=None):
        try:
            job = get_object_or_404(
                self.get_queryset()
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related(
                    Prefetch(
                        "jobemployee_set",
                        queryset=JobEmployee.objects.select_related("employee"),
                        to_attr="assigned_employees",
                    )
                ),
                pk=pk,
            )
            job_employee = JobEmployee.objects.filter(
                job=job, employee=request.user
            ).first()

            if job_employee.status not in EMPLOYEE_VALID_STATUSES:
                return Response({"results": {}})

            category_hierarchy = get_category_hierarchy(job)
            job_info = get_job_data(job, category_hierarchy, request=request)

            return Response({"results": job_info})
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="employee-jobs")
    def employee_jobs(self, request):
        try:
            employee_id = request.query_params.get("employee_id")
            job_employees = get_job_employees_from_employee_id(employee_id)
            filtered_job_employees = EmployeeJobFilter(
                request.GET, queryset=job_employees
            ).qs
            filtered_jobs = get_jobs_against_job_employees(filtered_job_employees)
            job_data = []

            page = self.paginate_queryset(filtered_jobs)
            if page is not None:
                job_data = [
                    get_job_data(
                        job,
                        get_category_hierarchy(job),
                        get_employee_earning_against_job(job, employee_id),
                        request=request,
                    )
                    for job in page
                ]
                return self.get_paginated_response(job_data)

            job_data = [
                get_job_data(
                    job,
                    get_category_hierarchy(job),
                    get_employee_earning_against_job(job, employee_id),
                    request=request,
                )
                for job in filtered_jobs
            ]

            return Response({"results": job_data})
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="employee-jobs-in-date-range")
    def employee_jobs_in_date_range(self, request):
        try:

            employee_id = request.query_params.get("employee_id")
            date_range = request.query_params.get("date_range")

            if not employee_id or not date_range:
                raise Exception("Both employee_id and date_range are required.")

            filtered_jobs = get_employee_jobs_in_date_range(
                employee_id,
                date_range,
                filterset_class=self.filterset_class,
                request=request,
            )

            # Paginate and serialize
            page = self.paginate_queryset(filtered_jobs)
            if page is not None:
                job_data = [
                    get_job_data(
                        job,
                        get_category_hierarchy(job),
                        get_employee_earning_against_job(job, employee_id),
                    )
                    for job in page
                ]
                return self.get_paginated_response(job_data)

            job_data = [
                get_job_data(
                    job,
                    get_category_hierarchy(job),
                    get_employee_earning_against_job(job, employee_id),
                )
                for job in filtered_jobs
            ]

            return Response({"results": job_data})
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["post"], url_path="repeat-job")
    def repeat_jobs(self, request, *args, **kwargs):

        try:
            job_id = request.data.get("job_id")
            original_job = get_job_with_job_employees_by_id(int(job_id))

            if not original_job:
                raise ValidationError("Job doesn't exist.")

            if original_job.status != JobStatus.COMPLETED.value:
                raise ValidationError(
                    "You cannot repeat previous job which is not completed."
                )

            filtered_slots_by_employees = {}
            employees = original_job.job_employees
            for emp in employees:
                filtered_slots_by_employees[emp.employee.id] = emp.count
            if not filtered_slots_by_employees:
                raise ValidationError("No employees found for the job.")

            timestamp_ms = request.data.get("scheduled_time")

            scheduled_time = convert_epoch_to_datetime(str(timestamp_ms))

            if scheduled_time < datetime.now():
                raise Exception(JobResponse.JOB_400_INVALID_SCHEDULE_TIME)

            number_of_hours = get_job_hours(original_job)
            number_of_employees = get_job_employees(original_job)

            check_slots = check_slots_availability(
                original_job.segregation_type.id,
                scheduled_time,
                number_of_hours,
                number_of_employees,
                with_employees=True,
                employees=filtered_slots_by_employees,
            )

            if not check_slots:
                raise Exception(JobResponse.JOB_400_INVALID_SLOTS)
            if original_job:
                with transaction.atomic():
                    try:

                        new_job = {
                            "client": original_job.client,
                            "segregation_type": original_job.segregation_type.id,
                            "schedule_medium": original_job.schedule_medium,
                            "status": original_job.status,
                            "no_of_hours": original_job.no_of_hours,
                            "no_of_employees": original_job.no_of_employees,
                            "address": original_job.address,
                            "latitude": original_job.latitude,
                            "longitude": original_job.longitude,
                            "price": original_job.price,
                            "additional_notes": original_job.additional_notes,
                        }
                        serializer = self.get_serializer(data=new_job)

                        if serializer.is_valid():
                            job = serializer.save()

                            job.prev_job = original_job
                            job.save()
                            booking_data = {
                                "job": job.id,
                                "scheduled_time": datetime.now().time(),
                                "start_time": scheduled_time.time(),
                                "date": scheduled_time.date(),
                            }
                            booking_serializer = BookingSerializer(data=booking_data)

                            if booking_serializer.is_valid():
                                job.status = JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value
                                job.save(update_fields=["status"])
                                booking_serializer.save()
                            else:
                                raise ValidationError(
                                    format_serializer_errors(serializer=serializer)
                                )

                            notifications = []

                            for job_employee in original_job.job_employees:

                                JobEmployee.objects.create(
                                    job=job,
                                    employee=job_employee.employee,
                                    count=job_employee.count,
                                    status=job_employee.status,
                                )

                                employee = get_employee_or_service_provider(
                                    job_employee.employee.id
                                )
                                count = job_employee.count
                                update_or_remove_employee_slots(job, employee, count)

                                message = f"Job is assigned to you"

                                notifications.append(
                                    Notification(
                                        recipient_id=employee.id,
                                        message=message,
                                        is_read=False,
                                    )
                                )

                            job.status = JobStatus.EMPLOYEE_ACCEPTED.value
                            job.save()
                            Notification.objects.bulk_create(notifications)
                            return Response(
                                {
                                    "details": JobResponse.JOB_201_CREATION,
                                    "data": serializer.data,
                                },
                                status=status.HTTP_201_CREATED,
                            )
                        else:

                            raise ValidationError(
                                format_serializer_errors(serializer=serializer)
                            )
                    except Exception as e:
                        transaction.set_rollback(True)
                        return Response(
                            {
                                "error": f"{JobResponse.JOB_400_CREATION_ERROR} {str(e)}",
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_CREATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-status",
        permission_classes=[IsAuthenticated, CanUpdateJobStatus],
    )
    def update_status(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    job = self.get_object()

                    new_status = request.data.get("status")
                    validate_status_update_payload(new_status, request.data)
                    proof_of_completion = request.data.getlist(
                        "proof_of_completion", None
                    )
                    user = get_user_from_token(request)

                    # --------------------- Handles Completion of Job Only if its in Progress------------------------
                    user_type = user._get_user_type()

                    if new_status == EmployeeJobStatus.EMPLOYEE_ARRIVING.value:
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

                        if accepted_count != get_job_employees(job):
                            raise Exception(JobResponse.JOB_400_INVALID_ARRIVAL_STATUS)

                    if new_status == JobStatus.COMPLETED.value:
                        if job.status == JobStatus.COMPLETED.value:
                            if not JobEmployee.objects.filter(
                                job=job, status=EmployeeJobStatus.IN_PROGRESS.value
                            ).exists():
                                raise Exception(
                                    JobResponse.JOB_400_INVALID_Complete_STATUS
                                )
                        elif job.status != JobStatus.IN_PROGRESS.value:
                            raise Exception(JobResponse.JOB_400_INVALID_Complete_STATUS)

                    # --------------------- Handles Client Side Cancellation of Job Only if Employees has not started commute------------------------

                    if user_type == UserTypes.CLIENT.value:
                        cancellation_reason = request.data.get(
                            "cancellation_reason", None
                        )
                        handle_client_status_update(
                            job, new_status, cancellation_reason
                        )

                    # --------------------- Handles Worker Side Cancellation of Job------------------------
                    # Cancels Job if reason is no show.
                    # restrict only employees that they can start only one job at a time.

                    if (
                        user._get_user_type() == UserTypes.EMPLOYEE.value
                        or user._get_user_type() == UserTypes.SERVICE_PROVIDER.value
                    ):
                        # CHECK IF A JOB HAS ACTIVE INVENTORY REQUEST LINKED TO IT. RESTRICT CANCELLATION FROM WORKER SIDE

                        cancellation_reason = request.data.get(
                            "cancellation_reason", None
                        )
                        proof_of_start = request.data.getlist("proof_of_start", None)

                        if (
                            new_status == EmployeeJobStatus.CANCELLED.value
                            and not cancellation_reason
                        ):
                            raise Exception(
                                JobResponse.JOB_400_INVALID_EMPLOYEE_CANCEL_STATUS
                            )
                        if new_status == EmployeeJobStatus.CANCELLED.value:
                            inventory_request = get_active_inventory_requests_of_job(
                                job
                            )
                            if inventory_request:
                                raise Exception(
                                    JobResponse.JOB_400_INVALID_CANCELLATION_JOB_HAS_INVENTORY
                                )
                        proof_of_arrival = request.data.getlist(
                            "proof_of_arrival", None
                        )
                        handle_employee_status_update(
                            job,
                            user,
                            new_status,
                            cancellation_reason,
                            proof_of_arrival,
                            proof_of_start,
                        )

                    serializer = self.get_serializer(
                        job, data=request.data, partial=True
                    )

                    if serializer.is_valid():

                        if new_status == EmployeeJobStatus.COMPLETED.value:
                            if JobEmployee.objects.filter(
                                job=job, status__in=[EmployeeJobStatus.COMPLETED.value]
                            ).count() == get_job_employees(job):

                                serializer.save()

                        elif user_type in [
                            UserTypes.CLIENT.value,
                            UserTypes.COORDINATOR.value,
                        ] or (
                            user_type
                            in [
                                UserTypes.EMPLOYEE.value,
                                UserTypes.SERVICE_PROVIDER.value,
                            ]
                            and not (
                                new_status == EmployeeJobStatus.CANCELLED.value
                                and cancellation_reason
                                != CancellationReason.NO_SHOW.value
                            )
                        ):

                            serializer.save()

                        if serializer.data.get("status") == JobStatus.COMPLETED.value:

                            def post_commit_action():
                                job_completion_refund_task.delay(job.id)

                            transaction.on_commit(post_commit_action)

                        elif serializer.data.get("status") == JobStatus.CANCELLED.value:

                            def post_commit_action():
                                job_cancellation_refund_task.delay(job.id)

                            transaction.on_commit(post_commit_action)

                        if serializer.data.get("status") in [
                            JobStatus.COMPLETED.value,
                            JobStatus.CANCELLED.value,
                            JobStatus.ESCALATED_TO_COORDINATOR.value,
                        ]:
                            if job.add_on_service_job:

                                job.add_on_service_job.status = serializer.data.get(
                                    "status"
                                )
                                job.add_on_service_job.save()

                            used_items = handle_job_completion(
                                job,
                                user,
                                new_status=new_status,
                                request=request,
                                proof_of_completion=proof_of_completion,
                            )
                            for item in used_items:
                                notify_low_stock_on_change(item)

                        send_notification_to_client_on_job_status_update(
                            job,
                            user,
                            new_status,
                        )

                    else:
                        raise ValidationError(
                            format_serializer_errors(serializer=serializer)
                        )
                    serializer = self.get_serializer(job)
                    job.refresh_from_db()
                    new_job = self._get_prefetched_job(job.id)

                    job_data = get_job_data(
                        new_job,
                        get_category_hierarchy(new_job),
                        request=request,
                    )

                    return Response({"results": job_data}, status=status.HTTP_200_OK)
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_UPDATION_ERROR} {str(e)}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-feedback-and-rating",
        permission_classes=[IsAuthenticated, CanUpdateFeedback],
    )
    def update_Feedback_and_rating(self, request, pk=None):

        try:

            with transaction.atomic():
                try:
                    validate_request_keys(
                        request.data,
                        required_keys=["rating", "feedback"],
                        optional_keys=["client_feedback_media"],
                    )
                    client_feedback_media = request.data.getlist(
                        "client_feedback_media", []
                    )

                    if len(client_feedback_media) > 3:
                        raise Exception(
                            JobResponse.JOB_400_CREATION_ERROR_MAX_UPLOAD_REACH
                        )
                    job = self.get_object()
                    if job.status != JobStatus.COMPLETED.value:
                        raise Exception(JobResponse.JOB_400_FEEDBACK_INVALID_STATUS)

                    serializer = self.get_serializer(
                        job, data=request.data, partial=True
                    )
                    if serializer.is_valid():

                        serializer.save()
                        user = get_user_from_token(request)
                        if len(client_feedback_media) > 0:
                            upload_media(
                                job,
                                client_feedback_media,
                                MediaType.CLIENT_FEEDBACK.value,
                                user,
                            )

                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                    job = self._get_prefetched_job(pk)
                    job_data = get_job_data(
                        job, get_category_hierarchy(job), request=request
                    )
                    return Response(job_data, status=status.HTTP_200_OK)
                except Exception as e:
                    transaction.set_rollback(True)
                    return Response(
                        {
                            "error": f"{JobResponse.JOB_400_UPDATION_ERROR} {str(e)}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_UPDATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="assign_employees",
        permission_classes=[IsAdminOrSuperAdmin],
    )
    def assign_employees(self, request, pk=None):
        with transaction.atomic():
            try:

                job = self.get_object()
                if list(request.data.keys()) != ["employee_ids"]:
                    raise Exception("Request body must contain only employee_ids key.")

                employee_ids = request.data.get("employee_ids", None)
                import json

                employee_ids = json.loads(employee_ids)
                if not isinstance(employee_ids, list):
                    raise Exception("employee_ids must be a list.")
                if len(employee_ids) == 0:
                    raise Exception("employee_ids must not be empty.")
                if job.booking.date < datetime.today().date():
                    raise ValueError("Can not assign employee(s)to a past job.")
                total_count = (
                    JobEmployee.objects.filter(
                        job=job,
                        status__in=[
                            EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                            EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                            EmployeeJobStatus.IN_PROGRESS.value,
                            EmployeeJobStatus.COMPLETED.value,
                        ],
                    ).aggregate(total=Sum("count"))["total"]
                    or 0.0
                )

                accepted_employees = total_count
                required_employees = get_job_employees(job)

                if accepted_employees == required_employees:
                    raise Exception("All employees are already assigned to this job.")

                remaining_employees = required_employees - accepted_employees
                if len(employee_ids) > remaining_employees:
                    raise Exception(
                        f"Only {remaining_employees} employees can be assigned to this job anymore."
                    )

                available_employees_slot = (
                    get_all_available_slots_with_spillage_against_date(
                        str(job.booking.date),
                        int(get_job_hours(job)),
                        int(len(employee_ids)),
                        job.segregation_type.id,
                        job,
                        assignment=True,
                    )
                )
                if len(available_employees_slot) == 0:
                    raise Exception(
                        "No employees are available for this job at this time."
                    )

                available_employee_ids = list(
                    available_employees_slot[0]["employees"].keys()
                )
                invalid_ids = [
                    emp_id
                    for emp_id in employee_ids
                    if emp_id not in available_employee_ids
                ]

                if invalid_ids:
                    raise Exception(
                        f"The following employee IDs are not available for this job: {invalid_ids}"
                    )

                for id in employee_ids:
                    employee = get_employee_or_service_provider(id)
                    if JobEmployee.objects.filter(
                        job=job,
                        employee=employee,
                        status__in=[
                            EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                            EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                            EmployeeJobStatus.IN_PROGRESS.value,
                            EmployeeJobStatus.COMPLETED.value,
                        ],
                    ).first():
                        raise Exception(
                            f"Employee with id {id} is already assigned to this job."
                        )
                    else:
                        JobEmployee.objects.update_or_create(
                            job=job,
                            employee=employee,
                            defaults={
                                "status": EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                            },
                        )

                    update_or_remove_employee_slots(job, employee, 1)

                total_count = (
                    JobEmployee.objects.filter(
                        job=job,
                        status__in=[
                            EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                            EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                            EmployeeJobStatus.IN_PROGRESS.value,
                            EmployeeJobStatus.COMPLETED.value,
                        ],
                    ).aggregate(total=Sum("count"))["total"]
                    or 0.0
                )
                if total_count == required_employees:
                    job.status = JobStatus.EMPLOYEE_ACCEPTED.value
                    job.save()
                else:
                    job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                    job.save()

                payload = {
                    "data_id": str(job.id),
                    "type": "job_update",
                }
                from users.models import Employee

                for id in employee_ids:
                    payload["worker_id"] = str(id)
                    employee = Employee.objects.filter(id=id).first()
                    push_notification_to_user(
                        user=job.client,
                        title="Worker Assigned",
                        message=f"{employee.first_name} assigned to your {job.segregation_type.category.name} job.",
                        type="WORKER_ASSIGNED",
                        data_id=job.id,
                    )

                    send_silent_notification_to_user(
                        user=employee, data_payload=payload
                    )
                payload["client_id"] = str(job.client.id)

                send_silent_notification_to_user(user=job.client, data_payload=payload)

                job = self._get_prefetched_job(pk)
                job_data = get_job_data(
                    job,
                    get_category_hierarchy(job),
                    request=request,
                )

                return Response({"results": job_data}, status=status.HTTP_200_OK)
            except Exception as e:
                transaction.set_rollback(True)
                err_message = clean_error_message(str(e))
                return Response(
                    {
                        "error": f"{err_message}",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

    @action(
        detail=True,
        methods=["patch"],
        url_path="complete-job",
        permission_classes=[IsAdminOrSuperAdmin],
    )
    def complete_job(self, request, pk=None):
        try:
            job = self.get_object()
            job = self._get_prefetched_job(pk)
            job.status = JobStatus.COMPLETED.value
            job.save()
            job_data = get_job_data(
                job,
                get_category_hierarchy(job),
                request=request,
            )

            return Response({"results": job_data}, status=status.HTTP_200_OK)
        except Exception as e:
            err_message = clean_error_message(str(e))

    @action(
        detail=True,
        methods=["get"],
        url_path="employee-jobs-in-time-range",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def employee_jobs_in_time_range(self, request, pk=None):
        try:
            employee_id = request.query_params.get("employee_id", None)
            if not employee_id:
                raise Exception("employee_id is required.")
            segregation_type_id = request.query_params.get("segregation_type_id", None)
            hours = request.query_params.get("hours", None)

            if hours is None and segregation_type_id is None:
                raise Exception("Either provide Hours or segregation_type_id.")

            if segregation_type_id:
                segregation = get_segregation_type_or_404(segregation_type_id)
                if segregation.job_type == JobType.FIXED.value:
                    hours = segregation.no_of_hours
                else:
                    if hours is None:
                        raise Exception("Hours is required for HOURLY job type.")

            if not hours:
                raise Exception(
                    "Hours must be provided either directly or via segregation_type."
                )
            hours = float(hours)
            from django.utils.timezone import now, timedelta

            job = self._get_prefetched_job(pk)

            job_start_date_time = datetime.combine(
                job.booking.date, job.booking.start_time
            )
            time_from = job_start_date_time + timedelta(int(get_job_hours(job)))
            time_to = time_from + timedelta(hours=hours)

            overlapping_jobs = (
                Job.objects.filter(
                    employees__id=employee_id,
                    booking__start_time__gte=time_from,
                    booking__start_time__lte=time_to,
                )
                .distinct()
                .exclude(id=job.id)
                .select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related(
                    Prefetch(
                        "jobemployee_set",
                        queryset=JobEmployee.objects.select_related("employee"),
                        to_attr="assigned_employees",
                    )
                )
            )

            page = self.paginate_queryset(overlapping_jobs)
            if page is not None:
                job_data = [
                    get_job_data(
                        job,
                        get_category_hierarchy(job),
                        get_employee_earning_against_job(job, employee_id),
                        request=request,
                    )
                    for job in page
                ]
                return self.get_paginated_response(job_data)

            job_data = [
                get_job_data(
                    job,
                    get_category_hierarchy(job),
                    get_employee_earning_against_job(job, employee_id),
                    request=request,
                )
                for job in overlapping_jobs
            ]

            return Response({"results": job_data}, status=status.HTTP_200_OK)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["post"],
        url_path="accept",
    )
    def accept(self, request, *args, **kwargs):
        """Allows an employee to accept a pending job assignment."""

        try:
            worker = get_user_from_token(request)

            with transaction.atomic():
                job = Job.objects.select_for_update().get(id=kwargs["pk"])

                if job.status not in [
                    JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                    JobStatus.ESCALATED_TO_COORDINATOR.value,
                ]:
                    return Response(
                        {
                            "error": f"{JobResponse.JOB_400_REQUEST_INVALID_JOB_STATUS.value}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                employee = Employee.objects.select_for_update().get(id=worker.id)

                number_of_hours = get_job_hours(job)
                number_of_employees = get_job_employees(job)

                job_emp = JobEmployee.objects.get(
                    job=job,
                    employee=employee,
                    status=EmployeeJobStatus.PENDING_REQUEST.value,
                )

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

                remaining_no_of_employees = int(number_of_employees) - accepted_count

                if remaining_no_of_employees <= 0:
                    job_emp.status = EmployeeJobStatus.INVALID.value
                    job_emp.save(update_fields=["status"])
                    return Response(
                        {"error": f"{JobResponse.JOB_400_ASSIGNMENT_INVALID.value}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                count = 1
                if worker._get_user_type() == UserTypes.SERVICE_PROVIDER.value:
                    workload_limit = worker.workload_limit or 0

                    if workload_limit <= 0:
                        job_emp.status = EmployeeJobStatus.INVALID.value
                        job_emp.save(update_fields=["status"])
                        return Response(
                            {
                                "error": f"{JobResponse.JOB_400_ASSIGNMENT_INVALID_WORKLOAD.value}"
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    count = min(workload_limit, remaining_no_of_employees)

                scheduled_time = datetime.combine(
                    job.booking.date, job.booking.start_time
                )

                check_slots = check_slots_availability(
                    job.segregation_type.id,
                    scheduled_time,
                    number_of_hours,
                    number_of_employees,
                    with_employees=True,
                    employees={employee.id: count},
                )

                if not check_slots:
                    job_emp.status = EmployeeJobStatus.INVALID.value
                    job_emp.save(update_fields=["status"])
                    return Response(
                        {"error": f"{JobResponse.JOB_400_WORKER_UNAVAILABLE.value}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                update_or_remove_employee_slots(job, employee, count)
                job_emp.status = EmployeeJobStatus.EMPLOYEE_ACCEPTED.value
                job_emp.count = count
                job_emp.save(update_fields=["status", "count"])

                if remaining_no_of_employees + count == int(number_of_employees):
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

                payload = {
                    "data_id": str(job.id),
                    "type": "job_accepted",
                    "worker_id": str(employee.id),
                }
                transaction.on_commit(
                    lambda: (
                        push_notification_to_user(
                            user=employee,
                            title="Job Accepted",
                            message=f"You accepted {job.segregation_type.category.name} job.",
                            type="JOB_ACCEPTED",
                            data_id=job.id,
                        ),
                        push_notification_to_user(
                            user=job.client,
                            title="Worker Accepted Your Job",
                            message=f"{job.segregation_type.category.name} job created.  Job accepted by {employee.first_name}",
                            type="JOB_ACCEPTED",
                            data_id=job.id,
                        ),
                        push_real_time_notification_to_user(
                            user=job.client,
                            title="Worker Accepted Your Job",
                            body=f"{employee.first_name} accepted {job.segregation_type.category.name} job",
                            type="JOB_ACCEPTED",
                            data_id=job.id,
                        ),
                        push_real_time_notification_to_user(
                            user=employee,
                            title="Job Accepted",
                            body=f" {job.segregation_type.category.name} Job accepted.",
                            type="JOB_ACCEPTED",
                            data_id=job.id,
                        ),
                        send_silent_notification_to_user(
                            user=employee, data_payload=payload
                        ),
                        pre_expiry_job_checkup_task.delay(job.id),
                    )
                )

                return Response(
                    {"details": f"{JobResponse.JOB_200_ASSIGNMENT.value}"},
                    status=status.HTTP_200_OK,
                )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_ASSIGNMENT_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["post"],
        url_path="reject",
    )
    def reject(self, request, *args, **kwargs):
        """Allows an employee to reject a pending job assignment."""

        try:
            employee = get_user_from_token(request)

            validate_request_keys(
                request_data=request.data, optional_keys=["rejection_reason"]
            )
            request_data = request.data.copy()
            request_data["status"] = EmployeeJobStatus.EMPLOYEE_REJECTED.value

            with transaction.atomic():
                try:
                    job = Job.objects.get(id=kwargs["pk"])
                    if job.status not in [
                        JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                        JobStatus.ESCALATED_TO_COORDINATOR.value,
                    ]:
                        return Response(
                            {
                                "error": f"{JobResponse.JOB_400_REQUEST_INVALID_JOB_STATUS.value}"
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    job_emp = JobEmployee.objects.get(
                        job=job,
                        employee=employee,
                        status=EmployeeJobStatus.PENDING_REQUEST.value,
                    )
                    serializer = JobEmployeeBasicSerializer(
                        job_emp, data=request_data, partial=True
                    )

                    if serializer.is_valid():
                        serializer.save()
                        transaction.on_commit(
                            lambda: pre_expiry_job_checkup_task.delay(job.id)
                        )
                        return Response(
                            {"details": f"{JobResponse.JOB_200_REJECTION.value}"},
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{JobResponse.JOB_400_REJECTION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{JobResponse.JOB_400_REJECTION_ERROR.value} {err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["get"],
        url_path="initiate-refund",
    )
    def initiate_refund(self, request, *args, **kwargs):
        """
        Initiates a refund by validating job status and returning refund-related job data.
        """
        try:
            job = self.get_object()
            if job.status not in [
                JobStatus.COMPLETED.value,
                JobStatus.CANCELLED.value,
                JobStatus.DISPUTED.value,
            ]:
                raise Exception(
                    "Refund can only be initiated against a Job that is Completed, Disputed, or Cancelled."
                )

            job_data = get_job_data_for_refund(
                job,
            )
            return Response({"data": job_data}, status=status.HTTP_200_OK)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="reschedule-job",
        permission_classes=[IsAuthenticated, IsAdminOrSuperAdmin],
    )
    def reschedule_job(self, request, pk=None):
        """Marks a job for rescheduling and notifies the client when no workers are available."""

        try:
            job = self._get_prefetched_job(pk)

            if job.status not in [
                JobStatus.ESCALATED_TO_COORDINATOR.value,
                JobStatus.PENDING_RESCHEDULING.value,
            ]:
                raise Exception("Rescheduling not allowed.")

            with transaction.atomic():
                job_datetime = datetime.combine(
                    job.booking.date, job.booking.start_time
                )
                job_datetime = job_datetime.replace(tzinfo=now().tzinfo)
                cutoff_time = now() + timedelta(minutes=30)

                if job_datetime >= cutoff_time:
                    accepted_employees = JobEmployee.objects.filter(
                        job=job, status=EmployeeJobStatus.EMPLOYEE_ACCEPTED.value
                    )
                    for job_emp in accepted_employees:
                        transaction.on_commit(
                            lambda: update_or_add_employee_slots.delay(
                                job.id, job_emp.employee.id, job_emp.count
                            )
                        )

                JobEmployee.objects.filter(job=job).delete()

                job.status = JobStatus.PENDING_RESCHEDULING.value
                job.save(update_fields=["status"])

                def after_commit():
                    push_notification_to_user(
                        user=job.client,
                        title="No Worker Available",
                        message="No worker is currently available. Please reschedule the job.",
                        type="WORKER_NOT_AVAILABLE",
                        data_id=job.id,
                    )

                transaction.on_commit(after_commit)
            job.refresh_from_db()
            job = (
                Job.objects.select_related(
                    "segregation_type", "segregation_type__category", "booking"
                )
                .prefetch_related(
                    Prefetch(
                        "jobemployee_set",
                        queryset=JobEmployee.objects.select_related("employee"),
                        to_attr="assigned_employees",
                    )
                )
                .get(id=job.id)
            )
            job_data = get_job_data(
                job,
                get_category_hierarchy(job),
                request=request,
            )
            return Response(
                {
                    "details": JobResponse.JOB_200_RESCHEDULE_NOTIFICATION.value,
                    "results": job_data,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{JobResponse.JOB_400_RESCHEDULE_NOTIFICATION_ERROR.value} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-job-schedule",
    )
    def update_job_schedule(self, request, pk=None):
        """Updates the job's schedule after rescheduling and reassigns workers accordingly."""

        try:
            job = self._get_prefetched_job(pk)

            if job.status != JobStatus.PENDING_RESCHEDULING.value:
                raise Exception(
                    "This job cannot be rescheduled. Only jobs with pending rescheduling status can be updated."
                )

            data = request.data.copy()
            validate_request_keys(request_data=data, required_keys=["scheduled_time"])

            timestamp_ms = data.get("scheduled_time")
            scheduled_time = convert_epoch_to_datetime(str(timestamp_ms))

            job_start_date_time = datetime.combine(
                job.booking.date, job.booking.start_time
            )
            if scheduled_time == job_start_date_time:
                raise Exception(
                    "The selected time slot is the same as the current schedule. Please choose a different time slot."
                )

            number_of_hours = get_job_hours(job)
            number_of_employees = get_job_employees(job)

            check_slots = check_slots_availability(
                job.segregation_type_id,
                scheduled_time,
                number_of_hours,
                number_of_employees,
            )

            if not check_slots:
                raise Exception(JobResponse.JOB_400_INVALID_SLOTS)

            with transaction.atomic():
                job.booking.scheduled_time = scheduled_time.time()
                job.booking.start_time = scheduled_time.time()
                job.booking.date = scheduled_time.date()
                job.booking.save(update_fields=["scheduled_time", "start_time", "date"])

                job.status = JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value
                job.save(update_fields=["status"])

                job_data = get_job_data(
                    job,
                    get_category_hierarchy(job),
                    request=request,
                )

                booking = BookingSerializer(job.booking).data
                job = JobSerializer(job).data

                def post_commit_actions():
                    worker_assignment_task.delay(job=job, booking=booking)

                transaction.on_commit(post_commit_actions)
                return Response(
                    {
                        "details": JobResponse.JOB_200_UPDATION.value,
                        "data": job_data,
                    },
                    status=status.HTTP_200_OK,
                )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{JobResponse.JOB_400_UPDATION_ERROR.value} {err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
