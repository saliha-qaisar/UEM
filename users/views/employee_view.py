import json
import os
import urllib.parse
from datetime import datetime, timedelta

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
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from jobs.enums.employee_job_status import EmployeeJobStatus
from jobs.enums.job_status import JobStatus
from jobs.models.job import Job, JobEmployee
from jobs.utils import (
    append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills,
    append_employee_in_associated_slots,
    check_overlap_shifts,
    update_slots_and_upcoming_jobs_of_offboarded_employees,
    update_slots_of_employee_according_to_shifts,
)
from jobs.utils.job_utility import get_job_employees, get_job_hours
from jobs.utils.request_utility import validate_request_keys
from jobs.utils.slot_utility import get_all_available_slots_with_spillage_against_date
from users.authentications import UserLoggedInAuthentication
from users.constants import EMPLOYEE_PUBLIC_ACTIONS
from users.enums import (
    DeliveryWorkerSkill,
    EmployeeResponse,
    GeneralActions,
    LeavesTypesStatus,
    UserResponse,
    UserStatus,
)
from users.filter_sets import EmployeeFilter
from users.models import Employee, LeaveType, Skill, UserToken
from users.permissions import (
    CanCreateOrViewAllEmployee,
    CanUpdateOrDeleteEmployee,
    CustomUserPermission,
    IsAdminOrSuperAdmin,
    IsEmployeeActive,
)
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer
from users.utils import (
    clean_error_message,
    decode_token,
    format_serializer_errors,
    generate_and_cached_otp,
    generate_auth_link,
    get_available_employees_for_slot,
    get_employee_or_404,
    send_auth_link,
    send_phone_otp,
)
from users.utils.assigned_leave_utils import create_assigned_leaves
from users.utils.celery_utils import process_csv_worker

load_dotenv(override=True)


OTP_ATTEMPT_LIMIT = int(os.getenv("OTP_ATTEMPT_LIMIT"))
OTP_BLOCK_TIME = int(os.getenv("OTP_BLOCK_TIME"))
PAGE_SIZE = int(os.getenv("PAGE_SIZE", 10))
MAX_PAGE_SIZE = int(os.getenv("MAX_PAGE_SIZE", 100))


def validate_employee_request(
    request, additional_required_keys=None, additional_optional_keys=None, partial=False
):
    # Common optional keys
    common_optional_keys = {
        "reporting_to",
        "base_salary",
        "payment_type_additional_pay",
        "type",
        "gender",
    }

    # Common required keys
    common_required_keys = {
        "skills",
        "effective_date",
        "shifts",
        "payment_type",
        "first_name",
        "last_name",
    }

    if partial:
        common_optional_keys.update(common_required_keys)
        common_required_keys = None

    required_keys = set(common_required_keys) if common_required_keys else set()
    if additional_required_keys:
        required_keys.update(additional_required_keys)

    optional_keys = set(common_optional_keys)
    if additional_optional_keys:
        optional_keys.update(additional_optional_keys)

    validate_request_keys(
        request, required_keys=required_keys, optional_keys=optional_keys
    )

    # Validate skills
    if "skills" in request:
        if request.get("skills") in [None, "[]", ""]:
            raise ValidationError("Please select at least one skill.")
        skills = json.loads(request["skills"])
        for skill in skills:
            skill = Skill.objects.get(id=skill)
            if (
                skill.name == DeliveryWorkerSkill.DELIVERY_WORKER.value
                and len(skills) > 1
            ):
                raise ValidationError(
                    "Delivery Supervisor skill is not allowed with any other skills."
                )

    # Validate shifts
    if "shifts" in request:
        if request.get("shifts") in [None, "[]", ""]:
            raise ValidationError("Please add at least one shift.")
        shifts = json.loads(request["shifts"])
        check_overlap_shifts(shifts)

    # Validate effective date
    if "effective_date" in request:
        effective_date = request["effective_date"]
        effective_date = datetime.strptime(effective_date, "%Y-%m-%d").date()
        if effective_date < datetime.now().date():
            raise ValidationError("Effective date cannot be in past.")


class CustomPagination(PageNumberPagination):
    page_size = PAGE_SIZE

    def paginate_queryset(self, queryset, request, view=None):
        page = request.query_params.get("page", None)

        if not page:
            return None

        return super().paginate_queryset(queryset, request, view)

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )

    def get_previous_link(self):
        if self.page.number == 2:
            base_url = self.request.build_absolute_uri(self.request.path)
            return f"{base_url}?page=1"
        return super().get_previous_link()


# Employee-specific validation keys
EMPLOYEE_REQUIRED_KEYS = {
    "nationality",
    "joining_date",
    "iqama_number",
    "iqama_expiry_date",
    "emergency_phone_number",
}

EMPLOYEE_OPTIONAL_KEYS = {
    "designation",
    "profile_picture",
}


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.filter(serviceprovider__isnull=True)
    serializer_class = EmployeeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["first_name", "last_name", "phone_number", "iqama_number"]
    filterset_class = EmployeeFilter
    pagination_class = CustomPagination

    def get_permissions(self):
        action = self.action or self.action_map.get(self.request.method.lower())

        if action in EMPLOYEE_PUBLIC_ACTIONS:
            return []
        if action in [GeneralActions.Login]:
            return [IsEmployeeActive()]
        if action in [
            GeneralActions.Retrieve,
            GeneralActions.List,
            GeneralActions.CREATE,
        ]:
            return [IsAuthenticated(), CanCreateOrViewAllEmployee()]
        elif action in [
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.UPDATE,
            GeneralActions.DESTROY,
        ]:
            return [IsAuthenticated(), CanUpdateOrDeleteEmployee()]
        elif action in ["get_valid_workers_against_job"]:
            return [IsAdminOrSuperAdmin()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    post_data = request.POST.copy()
                    validate_employee_request(
                        post_data,
                        additional_required_keys=EMPLOYEE_REQUIRED_KEYS,
                        additional_optional_keys=EMPLOYEE_OPTIONAL_KEYS,
                    )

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

            validate_employee_request(
                post_data,
                additional_required_keys=EMPLOYEE_REQUIRED_KEYS,
                additional_optional_keys=EMPLOYEE_OPTIONAL_KEYS,
            )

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
            validate_employee_request(
                post_data,
                additional_optional_keys=EMPLOYEE_REQUIRED_KEYS
                | EMPLOYEE_OPTIONAL_KEYS,
                partial=True,
            )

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
        url_path="bulk-create",
        url_name="bulk-create",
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
            allowed_extension = ".csv"
            file_extension = os.path.splitext(sheet_file.name)[1].lower()

            if file_extension != allowed_extension:
                return Response(
                    {
                        "detail": f"{EmployeeResponse.EMPLOYEE_400_INVALID_FORMAT} Allowed type: {allowed_extension}"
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
                    job=job, status=EmployeeJobStatus.EMPLOYEE_ACCEPTED.value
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

            if slots != []:

                employee_ids = list(slots[0]["employees"].keys())
                employees = Employee.objects.filter(
                    id__in=employee_ids, status=UserStatus.ACTIVE.value
                )

            page = self.paginate_queryset(employees)

            if page is not None:
                serializer = self.get_serializer(page, many=True)

                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(employees, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))

            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
