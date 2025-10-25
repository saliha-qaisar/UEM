import json
import os
import io
import csv
import urllib.parse
import logging
from datetime import datetime
from django.db.models import Q
from rest_framework.exceptions import NotFound
from celery import chain
from django.core.cache import cache
from django.db import transaction
from django.db.models import Sum
from django.forms import ValidationError
from django.shortcuts import redirect, render
from django_filters.rest_framework import DjangoFilterBackend
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.http import HttpResponse

from jobs.enums.employee_job_status import EmployeeJobStatus
from jobs.enums import JobStatus, MediaType
from jobs.models.job import Job, JobEmployee
from jobs.utils import (
    append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills,
    append_employee_in_associated_slots,
    update_slots_and_upcoming_jobs_of_offboarded_employees,
    update_slots_of_employee_according_to_shifts,
    validate_request_keys,
)
from jobs.serializers import JobEmployeeBasicSerializer
from jobs.utils.category_utility import parse_nested_querydict
from jobs.utils.job_utility import get_job_employees, get_job_hours
from jobs.utils.slot_utility import get_all_available_slots_with_spillage_against_date
from users.authentications import UserLoggedInAuthentication
from users.constants import (
    EMPLOYEE_OPTIONAL_KEYS,
    EMPLOYEE_PUBLIC_ACTIONS,
    EMPLOYEE_REQUIRED_KEYS,
)
from users.decorators.module_access_decorators import require_module_access
from users.enums import (
    DeliveryWorkerSkill,
    EmployeeResponse,
    GeneralActions,
    LeavesTypesStatus,
    UserResponse,
    UserStatus,
    UserTypes,
)
from users.filter_sets import EmployeeFilter
from users.models import Employee, LeaveType, Skill, UserToken
from users.pagination import CustomPagination
from users.permissions import (
    CanCreateOrViewAllEmployee,
    CanUpdateOrDeleteEmployee,
    CustomUserPermission,
    IsAdminOrSuperAdmin,
    IsEmployeeActive,
    CanUpdateNumberOfEmployee,
    IsEmployee,
)
from users.permissions.user_permission import Modules
from users.serializers import (
    EmployeeRegistrationSerializer,
    EmployeeSerializer,
    ServiceProviderSerializer,
)
from users.utils import (
    clean_error_message,
    decode_token,
    format_serializer_errors,
    generate_and_cached_otp,
    generate_auth_link,
    get_employee_or_404,
    send_auth_link,
    send_phone_otp,
    validate_employee_request,
)
from users.utils.assigned_leave_utils import create_assigned_leaves
from users.utils.celery_utils import process_csv_worker
from users.utils.user_utility import (
    delete_media_of_employee,
    get_user_from_token,
    save_media_for_employee,
)
from users.utils.employee_utility import (
    calculate_worker_summary,
    calculate_performance_metrics,
    calculate_revenue_metrics,
    get_dynamic_date_range,
    fetch_job_employee_data,
)
from django.utils.decorators import method_decorator

load_dotenv(override=True)

logger = logging.getLogger(__name__)


@require_module_access(Modules.WORKER)
class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.filter(serviceprovider__isnull=True)
    serializer_class = EmployeeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = [
        "first_name",
        "last_name",
        "phone_number",
        "iqama_number",
        "passport_number",
    ]
    filterset_class = EmployeeFilter
    pagination_class = CustomPagination
    required_module = Modules.WORKER
    skip_module_access_actions = ["list", "get_delivery_workers"]
    action_required_modules = {
        "get_valid_workers_against_job": [Modules.WORKER, Modules.JOB],
    }

    def get_permissions(self):
        action = self.action or self.action_map.get(self.request.method.lower())

        if action in EMPLOYEE_PUBLIC_ACTIONS:
            return []
        if action in [GeneralActions.Login]:
            return [IsEmployeeActive()]

        elif action in ["update_number"]:
            return [IsAuthenticated(), CanUpdateNumberOfEmployee()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:

                    post_data = request.POST.copy()
                    data = parse_nested_querydict(post_data)

                    json_data = data.copy()
                    for key, value in json_data.items():
                        if isinstance(value, (list, dict)):
                            json_data[key] = json.dumps(value)

                    validate_employee_request(
                        json_data,
                        additional_required_keys=EMPLOYEE_REQUIRED_KEYS,
                        additional_optional_keys=EMPLOYEE_OPTIONAL_KEYS,
                    )
                    iqama_urls_json = data.get("iqama_urls", None)
                    passport_urls_json = data.get("passport_urls", None)

                    shifts_string = post_data["shifts"]
                    if shifts_string:
                        shifts_dict = json.loads(shifts_string)

                    effective_date = post_data["effective_date"]
                    effective_date = datetime.strptime(effective_date, "%Y-%m-%d")

                    post_data["shifts"] = json.dumps(shifts_dict)

                    serializer = EmployeeRegistrationSerializer(data=post_data)
                    if serializer.is_valid():
                        employee = serializer.save()
                        leaves = LeaveType.objects.filter(
                            status=LeavesTypesStatus.ACTIVE.value
                        )
                        create_assigned_leaves([employee], leaves)
                        user = get_user_from_token(request)
                        save_media_for_employee(
                            media_urls_json=iqama_urls_json,
                            obj=employee,
                            user=user,
                            media_type=MediaType.IQAMA.value,
                        )
                        save_media_for_employee(
                            media_urls_json=passport_urls_json,
                            obj=employee,
                            user=user,
                            media_type=MediaType.PASSPORT.value,
                        )

                        auth_link = generate_auth_link(employee)
                        if os.environ.get("ENVIRONMENT") == "production":
                            send_auth_link(employee.phone_number, auth_link)
                            return Response(
                                {
                                    "details": EmployeeResponse.EMPLOYEE_201_CREATION_AND_AUTH_LINK,
                                    "data": serializer.data,
                                },
                                status=status.HTTP_201_CREATED,
                            )
                        else:
                            return Response(
                                {
                                    "details": EmployeeResponse.EMPLOYEE_201_CREATION,
                                    "data": serializer.data,
                                    "auth_link": auth_link,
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
                            "error": f"{EmployeeResponse.EMPLOYEE_400_CREATION_ERROR} {err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{EmployeeResponse.EMPLOYEE_400_CREATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        try:

            post_data = request.POST.copy()
            data = parse_nested_querydict(post_data)
            json_data = data.copy()
            for key, value in json_data.items():
                if isinstance(value, (list, dict)):
                    json_data[key] = json.dumps(value)

            validate_employee_request(
                json_data,
                additional_required_keys=EMPLOYEE_REQUIRED_KEYS,
                additional_optional_keys=EMPLOYEE_OPTIONAL_KEYS,
            )

            iqama_urls_json = data.get("iqama_urls", None)
            passport_urls_json = data.get("passport_urls", None)
            shifts_string = post_data["shifts"]
            post_data.pop("shifts")
            shifts_dict = {}
            if post_data["profile_picture"] == "":
                post_data["profile_picture"] = None

            if shifts_string:
                shifts_dict = json.loads(shifts_string)

            effective_date = post_data["effective_date"]
            effective_date = datetime.strptime(effective_date, "%Y-%m-%d")

            instance = self.get_object()
            previous_skill_ids = set(instance.skills.values_list("id", flat=True))

            post_data["shifts"] = json.dumps(shifts_dict)
            serializer = EmployeeSerializer(instance, data=post_data)
            if serializer.is_valid():
                serializer.save()
                employee = serializer.instance

                delete_media_of_employee(obj=employee)
                user = get_user_from_token(request)
                save_media_for_employee(
                    media_urls_json=iqama_urls_json,
                    obj=employee,
                    user=user,
                    media_type=MediaType.IQAMA.value,
                )
                save_media_for_employee(
                    media_urls_json=passport_urls_json,
                    obj=employee,
                    user=user,
                    media_type=MediaType.PASSPORT.value,
                )
                if post_data.get("status", None) == UserStatus.OFF_BOARDED.value:
                    update_slots_and_upcoming_jobs_of_offboarded_employees.delay(
                        user_id=serializer.instance.id
                    )
                if post_data.get("status", None) != UserStatus.OFF_BOARDED.value:
                    current_skill_ids = set(
                        serializer.instance.skills.values_list("id", flat=True)
                    )
                    newly_added_skills = list(current_skill_ids - previous_skill_ids)
                    deleted_skills = list(previous_skill_ids - current_skill_ids)

                    chain(
                        update_slots_of_employee_according_to_shifts.si(
                            serializer.instance.id
                        ),
                        append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills.si(
                            added_skills=newly_added_skills,
                            deleted_skills=deleted_skills,
                            employee_id=serializer.instance.id,
                        ),
                    ).delay()
                return Response(
                    {
                        "details": EmployeeResponse.EMPLOYEE_200_UPDATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{EmployeeResponse.EMPLOYEE_400_UPDATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            post_data = request.POST.copy()
            data = parse_nested_querydict(post_data)
            json_data = data.copy()
            for key, value in json_data.items():
                if isinstance(value, (list, dict)):
                    json_data[key] = json.dumps(value)

            validate_employee_request(
                json_data,
                additional_optional_keys=EMPLOYEE_REQUIRED_KEYS
                | EMPLOYEE_OPTIONAL_KEYS,
                partial=True,
            )
            iqama_urls_json = data.get("iqama_urls", None)
            passport_urls_json = data.get("passport_urls", None)

            shifts = []

            post_data = request.POST.copy()
            effective_date = post_data.get("effective_date", None)

            if "shifts" in post_data:
                shifts = (
                    json.loads(post_data.get("shifts", []))
                    if isinstance(post_data.get("shifts", []), str)
                    else post_data.get("shifts", [])
                )

            if (
                "profile_picture" in post_data
                and post_data.get("profile_picture", None) == ""
            ):
                post_data["profile_picture"] = None

            if bool(effective_date) != bool(shifts):
                raise ValidationError(
                    "Effective date and shifts must be provided together."
                )

            instance = self.get_object()

            if shifts != []:
                post_data.pop("shifts")
                post_data["shifts"] = json.dumps(shifts)

            previous_skill_ids = None
            set_skills = False
            set_shifts = False
            if "skills" in post_data:
                set_skills = True
                skills = json.loads(post_data["skills"])
                for skill in skills:
                    skill = Skill.objects.get(id=skill)
                    if (
                        skill.name == DeliveryWorkerSkill.DELIVERY_WORKER
                        and skills.count() > 1
                    ):
                        raise ValidationError(
                            "Delivery Supervisor skill is not allowed with any other skills."
                        )

                previous_skill_ids = set(instance.skills.values_list("id", flat=True))
            serializer = EmployeeSerializer(instance, data=post_data, partial=True)

            if serializer.is_valid():
                serializer.update(instance, validated_data=post_data, partial=True)
                employee = serializer.instance
                user = get_user_from_token(request)
                if iqama_urls_json:
                    delete_media_of_employee(obj=employee, type=MediaType.IQAMA.value)
                    save_media_for_employee(
                        media_urls_json=iqama_urls_json,
                        obj=employee,
                        user=user,
                        media_type=MediaType.IQAMA.value,
                    )

                if passport_urls_json:
                    delete_media_of_employee(
                        obj=employee, type=MediaType.PASSPORT.value
                    )
                    save_media_for_employee(
                        media_urls_json=passport_urls_json,
                        obj=employee,
                        user=user,
                        media_type=MediaType.PASSPORT.value,
                    )

                if post_data.get("status", None) in [
                    UserStatus.OFF_BOARDED.value,
                    UserStatus.INACTIVE.value,
                ]:
                    UserToken.objects.filter(user=serializer.instance).delete()
                    update_slots_and_upcoming_jobs_of_offboarded_employees.delay(
                        user_id=serializer.instance.id
                    )

                if post_data.get("status", None) == UserStatus.ACTIVE.value:
                    append_employee_in_associated_slots.delay(serializer.instance.id)

                if (
                    post_data.get("status", None) != UserStatus.OFF_BOARDED.value
                    and effective_date
                    and post_data["shifts"]
                ):
                    set_shifts = True

                if set_shifts and set_skills:
                    current_skill_ids = set(
                        serializer.instance.skills.values_list("id", flat=True)
                    )
                    newly_added_skills = list(current_skill_ids - previous_skill_ids)
                    deleted_skills = list(previous_skill_ids - current_skill_ids)

                    chain(
                        update_slots_of_employee_according_to_shifts.si(
                            serializer.instance.id
                        ),
                        append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills.si(
                            added_skills=newly_added_skills,
                            deleted_skills=deleted_skills,
                            employee_id=serializer.instance.id,
                        ),
                    ).delay()

                elif set_shifts:
                    update_slots_of_employee_according_to_shifts.delay(
                        emp_id=serializer.instance.id
                    )

                elif set_skills:
                    current_skill_ids = set(
                        serializer.instance.skills.values_list("id", flat=True)
                    )
                    newly_added_skills = list(current_skill_ids - previous_skill_ids)
                    deleted_skills = list(previous_skill_ids - current_skill_ids)

                    append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills.delay(
                        added_skills=newly_added_skills,
                        deleted_skills=deleted_skills,
                        employee_id=serializer.instance.id,
                    )

                return Response(
                    {
                        "details": EmployeeResponse.EMPLOYEE_200_UPDATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{EmployeeResponse.EMPLOYEE_400_UPDATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-number",
    )
    def update_number(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if not request.data:
                raise Exception(
                    "You must update either phone number or emergency phone number."
                )

            validate_request_keys(
                request_data=request.data,
                optional_keys=["phone_number", "emergency_phone_number"],
            )

            phone_number = request.data.get("phone_number", None)
            if phone_number:
                if instance.phone_number == phone_number:
                    raise Exception(
                        "The provided phone number matches the existing one."
                    )

            emergency_phone_number = request.data.get("emergency_phone_number", None)
            if emergency_phone_number:
                if instance.emergency_phone_number == emergency_phone_number:
                    raise Exception(
                        "The provided emergency phone number matches the existing one."
                    )

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(
                        instance, request.data, partial=True
                    )
                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": EmployeeResponse.EMPLOYEE_200_UPDATION.value,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{EmployeeResponse.EMPLOYEE_400_UPDATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{EmployeeResponse.EMPLOYEE_400_UPDATION_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="get-worker-data",
        permission_classes=[IsEmployee],
    )
    def get_worker_data(self, request, *args, **kwargs):
        try:
            user = get_user_from_token(request)
            if user._get_user_type() == UserTypes.EMPLOYEE:
                serializer = EmployeeSerializer(user)
            elif user._get_user_type() == UserTypes.SERVICE_PROVIDER:
                serializer = ServiceProviderSerializer(user)
            return Response(serializer.data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["post"],
        url_path="login",
        url_name="login",
    )
    def login(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")
            from notifications.models import Notification

            user = get_employee_or_404(phone_number)

            if user.is_blocked:
                return Response(
                    {"error": UserResponse.USER_400_BLOCKED},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if user:
                resend_otp = cache.get(f"resend_otp_{phone_number}")

                if resend_otp:
                    return Response(
                        {
                            "data": {"phone_number": phone_number},
                            "details": UserResponse.USER_200_EXISTING_OTP,
                        },
                        status=status.HTTP_200_OK,
                    )
                if os.environ.get("ENVIRONMENT") == "production":
                    send_phone_otp.apply_async((phone_number,))

                    return Response(
                        {
                            "data": {"phone_number": phone_number},
                            "details": UserResponse.USER_200_OTP_SENT,
                        },
                        status=status.HTTP_200_OK,
                    )
                else:
                    otp = generate_and_cached_otp(phone_number)
                    return Response(
                        {
                            "data": {"phone_number": phone_number, "otp": otp},
                            "details": UserResponse.USER_200_OTP_SENT,
                        },
                        status=status.HTTP_200_OK,
                    )
        except Exception as e:
            return Response(
                {
                    "error": UserResponse.USER_400_LOGIN_ERROR,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="sendAuth", url_name="send-auth")
    def send_auth(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")

            if not phone_number:
                return Response(
                    {"error": UserResponse.USER_401_UNAUTHORIZED},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            user = get_employee_or_404(phone_number)
            auth_link = generate_auth_link(user)
            if os.getenv("ENVIRONMENT") == "production":

                send_auth_link(user.phone_number, auth_link)

                return Response(
                    {"details": UserResponse.USER_200_SEND_AUTH_LINK},
                    status=status.HTTP_200_OK,
                )
            else:
                return Response(
                    {
                        "details": UserResponse.USER_200_SEND_AUTH_LINK,
                        "data": {"auth_link": auth_link},
                    },
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            return Response(
                {
                    "error": UserResponse.USER_400_AUTH_LINK_ERROR,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="auth", url_name="auth")
    def authenticate_link(self, request, *args, **kwargs):
        token = request.query_params.get("token")
        user_agent = request.headers.get("User-Agent", "").lower()

        if not token:
            return Response(
                {"error": UserResponse.USER_401_UNAUTHORIZED},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            payload = decode_token(token)
            employee_id = payload.get("id")
            phone_number = payload.get("phone_number")

            if not phone_number:
                return Response(
                    {"error": UserResponse.USER_401_UNAUTHORIZED},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            cached_token = cache.get(f"auth_token_{employee_id}")
            if not cached_token or cached_token != token:
                return Response(
                    {"error": UserResponse.USER_401_UNAUTHORIZED},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            cache.delete(f"auth_token_{employee_id}")

            if os.environ.get("ENVIRONMENT") == "production":
                send_phone_otp.apply_async((phone_number,))
                data = {"screen_name": "otp-varify", "phone_number": phone_number}
            else:
                otp = generate_and_cached_otp(phone_number)
                data = {
                    "screen_name": "otp-varify",
                    "phone_number": phone_number,
                    "otp": otp,
                }

            encoded_data = urllib.parse.quote(json.dumps(data))

            if "iphone" in user_agent or "ipad" in user_agent:
                return redirect(
                    "https://apps.apple.com/us/app/meem-client-app/idYOUR_APP_ID"
                )

            elif "android" in user_agent:
                return render(
                    request, "auth_redirect.html", {"encoded_data": encoded_data}
                )

            return Response(
                {"message": EmployeeResponse.EMPLOYEE_400_UNSUPPORTED_DEVICE},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {
                    "error": EmployeeResponse.EMPLOYEE_400_VERIFYING_LINK,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["post"],
        url_path="bulk-create-workers",
        url_name="bulk-create-workers",
        parser_classes=[MultiPartParser],
    )
    def bulk_create(self, request, *args, **kwargs):
        """
        Handles bulk employee creation via CSV upload.
        """
        try:
            sheet_file = request.FILES.get("sheet")
            if not sheet_file:
                return Response(
                    {"detail": EmployeeResponse.EMPLOYEE_400_SHEET_REQUIRED},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            allowed_extensions = [".csv", ".xls", ".xlsx"]
            file_extension = os.path.splitext(sheet_file.name)[1].lower()

            if file_extension not in allowed_extensions:
                return Response(
                    {
                        "detail": f"Invalid file format. Allowed types: {', '.join(allowed_extensions)}"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            file_path = f"/tmp/{sheet_file.name}"
            with open(file_path, "wb") as temp_file:
                for chunk in sheet_file.chunks():
                    temp_file.write(chunk)

            task = process_csv_worker.delay(file_path)

            return Response(
                {
                    "details": EmployeeResponse.EMPLOYEE_202_BULK_CREATION,
                    "data": {"task_id": task.id},
                },
                status=status.HTTP_202_ACCEPTED,
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="get-delivery-workers",
        url_name="get-delivery-workers",
    )
    def get_delivery_workers(self, request, *args, **kwargs):
        try:
            delivery_workers = Employee.objects.filter(
                skills__name=DeliveryWorkerSkill.DELIVERY_WORKER.value,
                status=UserStatus.ACTIVE.value,
            )
            page = self.paginate_queryset(delivery_workers)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = self.get_serializer(delivery_workers, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-valid-workers-against-job",
        url_name="get-valid-workers-against-job",
    )
    def get_valid_workers_against_job(self, request, *args, **kwargs):
        try:
            job_id = request.query_params.get("job_id", None)
            if not job_id:
                raise ValueError("job_id is required")
            job = Job.objects.get(id=job_id)
            if job.status in [JobStatus.COMPLETED.value, JobStatus.CANCELLED.value]:
                raise Exception("Job is already completed or cancelled.")

            start_time = job.booking.start_time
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

            slots = get_all_available_slots_with_spillage_against_date(
                str(job.booking.date),
                int(get_job_hours(job)),
                int(1),
                job.segregation_type.id,
                job,
                assignment=True,
            )
            employees = []

            if slots:
                employee_ids = list(slots[0]["employees"].keys())

                existing_employee_ids = JobEmployee.objects.filter(
                    job=job,
                    status__in=[
                        EmployeeJobStatus.EMPLOYEE_ACCEPTED.value,
                        EmployeeJobStatus.EMPLOYEE_ARRIVING.value,
                        EmployeeJobStatus.IN_PROGRESS.value,
                        EmployeeJobStatus.COMPLETED.value,
                    ],
                ).values_list("employee_id", flat=True)

                employees = Employee.objects.filter(
                    id__in=employee_ids, status=UserStatus.ACTIVE.value
                ).exclude(id__in=existing_employee_ids)

            page = self.paginate_queryset(employees)

            if page is not None:
                serializer = self.get_serializer(page, many=True)

                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(employees, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))

            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-job-requests",
        permission_classes=[IsAuthenticated, IsEmployee],
    )
    def get_job_requests(self, request, *args, **kwargs):
        try:
            worker = get_user_from_token(request)
            worker_jobs = JobEmployee.objects.filter(
                employee=worker, status=EmployeeJobStatus.PENDING_REQUEST.value
            )
            serializer = JobEmployeeBasicSerializer(worker_jobs, many=True)
            return Response(
                {"data": serializer.data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=["get"], url_path="metrics")
    def get_metrics(self, request, pk=None):
        """
        Get Metrics for Each Employee
        """
        try:
            employee = self.get_object()

            months_str = request.query_params.get("months", "1")
            try:
                num_months = int(months_str)
                if num_months not in [-1, 1, 2, 3, 6, 12]:
                    raise ValidationError(
                        {
                            "months": f"Invalid months: {num_months}. Must be one of: -1, 1, 2, 3, 6, 12"
                        }
                    )
            except (ValueError, TypeError):
                raise ValidationError(
                    {
                        "months": f"Invalid months parameter: {months_str}. Must be an integer."
                    }
                )

            start_date, end_date = get_dynamic_date_range(num_months)
            job_employees = fetch_job_employee_data(employee, start_date, end_date)

            if not job_employees.exists():
                logger.info(
                    f"No job data found for employee {pk} in period {start_date} to {end_date}"
                )

            employee_data = EmployeeSerializer(employee).data
            performance_metrics = calculate_performance_metrics(
                employee=employee,
                start_date=start_date,
                end_date=end_date,
                job_employees=job_employees,
                num_months=num_months,  # Added num_months
            )
            revenue_metrics = calculate_revenue_metrics(
                employee=employee,
                start_date=start_date,
                end_date=end_date,
                job_employees=job_employees,
                num_months=num_months,
            )

            response_data = {
                "employee": employee_data,
                "period": {
                    "months": num_months,
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                },
                "performance_metrics": performance_metrics,
                "revenue_metrics": revenue_metrics,
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Employee.DoesNotExist:
            logger.warning(f"Employee not found: {pk}")
            return Response(
                {"error": "Employee not found"}, status=status.HTTP_404_NOT_FOUND
            )
        except ValidationError as e:
            logger.warning(
                f"Validation error in get_metrics for employee {pk}: {e.detail}"
            )
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(
                f"Error calculating metrics for employee {pk}: {str(e)}", exc_info=True
            )
            return Response(
                {"error": "An unexpected error occurred while calculating metrics."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"], url_path="workers-list")
    def workers_list(self, request):
        """
        Get paginated list of all workers with summary metrics.
        """
        try:
            queryset = self.get_queryset()

            status_param = request.query_params.get("status", None)
            if status_param:
                status_list = [s.strip() for s in status_param.split(",")]
                queryset = queryset.filter(status__in=status_list)

            search_param = request.query_params.get("search", None)
            if search_param:
                queryset = queryset.filter(Q(first_name__icontains=search_param))

            skills_param = request.query_params.get("skills", None)
            if skills_param:
                skill_list = [s.strip() for s in skills_param.split(",")]
                queryset = queryset.filter(skills__name__in=skill_list).distinct()
            queryset = queryset.prefetch_related("skills", "addresses").order_by(
                "-created_at"
            )

            months_str = request.query_params.get("months", "1")

            try:
                num_months = int(months_str)
                if num_months not in [-1, 1, 2, 3, 6, 12]:
                    raise ValidationError(
                        {
                            "months": f"Invalid months: {num_months}. Must be one of: -1, 1, 2, 3, 6, 12"
                        }
                    )
            except (ValueError, TypeError):
                raise ValidationError(
                    {
                        "months": f"Invalid months parameter: {months_str}. Must be an integer."
                    }
                )

            start_date, end_date = get_dynamic_date_range(num_months)

            try:
                page = self.paginate_queryset(queryset)
            except NotFound:
                return Response(
                    {"error": "Invalid Page."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            data = []
            for employee in page if page is not None else queryset:
                try:

                    job_employees = fetch_job_employee_data(
                        employee, start_date, end_date
                    )
                    employee_data = EmployeeSerializer(employee).data

                    summary = calculate_worker_summary(
                        employee, start_date, end_date, job_employees
                    )

                    employee_data.update(summary)

                    data.append(employee_data)

                except Exception as e:
                    logger.error(
                        f"Error processing employee {employee.id}: {str(e)}",
                        exc_info=True,
                    )
                    continue

            if page is not None:
                return self.get_paginated_response(data)
            return Response(data, status=status.HTTP_200_OK)

        except ValidationError as e:
            logger.warning(f"Validation error in workers_list: {e.detail}")
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.error(f"Error in workers list: {str(e)}", exc_info=True)
            return Response(
                {"error": "An unexpected error occurred while fetching workers list."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        """
        Export filtered workers data to CSV.
        """
        try:
            queryset = self.get_queryset()

            status_param = request.query_params.get("status", None)
            if status_param:
                status_list = [s.strip() for s in status_param.split(",")]
                queryset = queryset.filter(status__in=status_list)

            search_param = request.query_params.get("search", None)
            if search_param:
                queryset = queryset.filter(
                    Q(first_name__icontains=search_param)
                    | Q(last_name__icontains=search_param)
                )

            skills_param = request.query_params.get("skills", None)
            if skills_param:
                skill_list = [s.strip() for s in skills_param.split(",")]
                queryset = queryset.filter(skills__name__in=skill_list).distinct()

            queryset = queryset.prefetch_related("skills").order_by("-created_at")

            months_str = request.query_params.get("months", "1")
            try:
                num_months = int(months_str)
                if num_months not in [-1, 1, 2, 3, 6, 12]:
                    raise ValidationError(
                        {
                            "months": f"Invalid months: {num_months}. Must be one of: -1, 1, 2, 3, 6, 12"
                        }
                    )
            except (ValueError, TypeError):
                raise ValidationError(
                    {
                        "months": f"Invalid months parameter: {months_str}. Must be an integer."
                    }
                )

            start_date, end_date = get_dynamic_date_range(num_months)

            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)

            headers = [
                "Employee ID",
                "First Name",
                "Last Name",
                "Phone Number",
                "Email",
                "Status",
                "Skills",
                "Total Jobs",
                "Accepted Jobs",
                "Completed Jobs",
                "Jobs Rejected",
                "Jobs Cancelled",
                "Acceptance Rate (%)",
                "Completion Rate (%)",
                "Average Rating",
                "Total Revenue (SAR)",
                "Completed Revenue (SAR)",
                "Revenue Per Job (SAR)",
                "Refunded Amount (SAR)",
                "Refunded Jobs Count",
                "Net Revenue (SAR)",
            ]
            writer.writerow(headers)

            for employee in queryset:
                try:
                    job_employees = fetch_job_employee_data(
                        employee, start_date, end_date
                    )  # Updated call
                    performance_metrics = calculate_performance_metrics(
                        employee=employee,
                        start_date=start_date,
                        end_date=end_date,
                        job_employees=job_employees,
                        num_months=num_months,  # Added num_months
                    )
                    revenue_metrics = calculate_revenue_metrics(
                        employee=employee,
                        start_date=start_date,
                        end_date=end_date,
                        job_employees=job_employees,
                        num_months=num_months,
                    )

                    skills = ", ".join([s.name for s in employee.skills.all()])

                    writer.writerow(
                        [
                            employee.id,
                            employee.first_name or "",
                            employee.last_name or "",
                            str(employee.phone_number) if employee.phone_number else "",
                            employee.email or "",
                            employee.status or "",
                            skills,
                            performance_metrics.get("total_jobs", 0),
                            performance_metrics.get("accepted_jobs", 0),
                            performance_metrics.get("completed_jobs", 0),
                            performance_metrics.get("jobs_rejected", 0),
                            performance_metrics.get("jobs_cancelled", 0),
                            f"{performance_metrics.get('acceptance_rate', 0):.2f}",
                            f"{performance_metrics.get('completion_rate', 0):.2f}",
                            f"{performance_metrics.get('average_client_rating', 0):.2f}",
                            f"{revenue_metrics.get('total_revenue', 0):.2f}",
                            f"{revenue_metrics.get('total_revenue', 0):.2f}",  # Fixed from previous response
                            f"{revenue_metrics.get('revenue_per_job', 0):.2f}",
                            f"{revenue_metrics.get('refunded_amount', 0):.2f}",
                            revenue_metrics.get("refunded_jobs_count", 0),
                            f"{revenue_metrics.get('net_revenue', 0):.2f}",
                        ]
                    )

                except Exception as e:
                    logger.error(
                        f"Error exporting employee {employee.id}: {str(e)}",
                        exc_info=True,
                    )
                    continue

            csv_content = csv_buffer.getvalue().encode("utf-8")
            csv_buffer.close()

            filename = f"workers_export_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"
            response = HttpResponse(csv_content, content_type="text/csv")
            response["Content-Disposition"] = f'attachment; filename="{filename}"'

            return response

        except ValidationError as e:
            logger.warning(f"Validation error in CSV export: {e.detail}")
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Error in CSV export: {str(e)}", exc_info=True)
            return Response(
                {"error": "An unexpected error occurred during CSV export."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
