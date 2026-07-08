import json
import os
from datetime import datetime

from celery import chain
from django.db import transaction
from django.forms import ValidationError
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser

from jobs.utils import (
    append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills,
    append_employee_in_associated_slots,
    update_slots_and_upcoming_jobs_of_offboarded_employees,
    update_slots_of_employee_according_to_shifts,
    validate_request_keys,
)
from jobs.utils.category_utility import parse_nested_querydict
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.constants import (
    EMPLOYEE_PUBLIC_ACTIONS,
    SERVICE_PROVIDER_OPTIONAL_KEYS,
    SERVICE_PROVIDER_REQUIRED_KEYS,
)
from users.decorators.module_access_decorators import require_module_access
from users.enums import (
    DeliveryWorkerSkill,
    GeneralActions,
    ServiceProviderResponse,
    UserStatus,
)
from users.enums.leaves_types_status import LeavesTypesStatus
from users.enums.user_types import UserTypes
from users.filter_sets import ServiceProviderFilter
from users.pagination import CustomPagination
from users.permissions import (
    CanCreateOrViewAllServiceprovider,
    CanUpdateOrDeleteServiceprovider,
    CustomUserPermission,
    IsserviceProviderActive,
    CanUpdateNumberOfServiceprovider,
)
from users.models import ServiceProvider, LeaveType, Skill
from users.permissions.user_permission import Modules
from users.serializers import (
    ServiceProviderRegistrationSerializer,
    ServiceProviderSerializer,
)
from users.utils import (
    delete_media_of_employee,
    get_user_from_token,
    save_media_for_employee,
    validate_employee_request,
)
from users.utils.celery_utils import process_service_provider_csv_worker
from users.utils.assigned_leave_utils import create_assigned_leaves
from users.utils.serializers_utility import (
    clean_error_message,
    format_service_provider_serializer_errors,
)


@require_module_access(Modules.WORKER)
class ServiceProviderViewSet(viewsets.ModelViewSet):
    queryset = ServiceProvider.objects.all()
    serializer_class = ServiceProviderSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = ServiceProviderFilter
    search_fields = [
        "workload_limit",
        "company_name",
        "vat_number",
        "iban_number",
        "company_registration_number",
        "first_name",
        "last_name",
        "phone_number",
    ]
    pagination_class = CustomPagination
    skip_module_access_actions = ["list"]

    def get_permissions(self):
        if self.action in EMPLOYEE_PUBLIC_ACTIONS:
            return []
        if self.action in [GeneralActions.Login]:
            return [IsserviceProviderActive()]

        elif self.action in ["update_info"]:
            return [IsAuthenticated(), CanUpdateNumberOfServiceprovider()]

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
                        additional_required_keys=SERVICE_PROVIDER_REQUIRED_KEYS,
                        additional_optional_keys=SERVICE_PROVIDER_OPTIONAL_KEYS,
                        user_type=UserTypes.SERVICE_PROVIDER,
                    )

                    media_urls_json = data.get("media_urls", None)
                    shifts_string = post_data["shifts"]
                    if shifts_string:
                        shifts_dict = json.loads(shifts_string)
                    effective_date = post_data["effective_date"]
                    effective_date = datetime.strptime(effective_date, "%Y-%m-%d")
                    post_data["shifts"] = json.dumps(shifts_dict)

                    serializer = ServiceProviderRegistrationSerializer(data=post_data)

                    if serializer.is_valid():
                        serializer.save()
                        service_provider = serializer.instance
                        leaves = LeaveType.objects.filter(
                            status=LeavesTypesStatus.ACTIVE.value
                        )
                        create_assigned_leaves([service_provider], leaves)
                        user = get_user_from_token(request)
                        save_media_for_employee(
                            media_urls_json=media_urls_json,
                            obj=service_provider,
                            user=user,
                        )
                        return Response(
                            {
                                "details": ServiceProviderResponse.SERVICE_PROVIDER_201_CREATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    return Response(
                        {
                            "error": format_service_provider_serializer_errors(
                                serializer=serializer
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_CREATION_ERROR} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        except Exception as e:
            return Response(
                {
                    "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_CREATION_ERROR} {str(e)}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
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
                        additional_required_keys=SERVICE_PROVIDER_REQUIRED_KEYS,
                        additional_optional_keys=SERVICE_PROVIDER_OPTIONAL_KEYS,
                        user_type=UserTypes.SERVICE_PROVIDER,
                    )

                    media_urls_json = data.get("media_urls", None)
                    shifts_string = post_data["shifts"]
                    post_data.pop("shifts")
                    shifts_dict = {}

                    if shifts_string:
                        shifts_dict = json.loads(shifts_string)

                    effective_date = post_data["effective_date"]
                    effective_date = datetime.strptime(effective_date, "%Y-%m-%d")

                    instance = self.get_object()
                    post_data["shifts"] = json.dumps(shifts_dict)

                    previous_skill_ids = set(
                        instance.skills.values_list("id", flat=True)
                    )

                    serializer = ServiceProviderSerializer(instance, data=post_data)

                    if serializer.is_valid():
                        serializer.save()
                        service_provider = serializer.instance

                        delete_media_of_employee(obj=service_provider)
                        user = get_user_from_token(request)
                        save_media_for_employee(
                            media_urls_json=media_urls_json,
                            obj=service_provider,
                            user=user,
                        )
                        if (
                            post_data.get("status", None)
                            == UserStatus.OFF_BOARDED.value
                        ):
                            update_slots_and_upcoming_jobs_of_offboarded_employees.delay(
                                user_id=serializer.instance.id
                            )
                        if (
                            post_data.get("status", None)
                            != UserStatus.OFF_BOARDED.value
                        ):

                            current_skill_ids = set(
                                serializer.instance.skills.values_list("id", flat=True)
                            )
                            newly_added_skills = list(
                                current_skill_ids - previous_skill_ids
                            )
                            deleted_skills = list(
                                previous_skill_ids - current_skill_ids
                            )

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
                                "details": ServiceProviderResponse.SERVICE_PROVIDER_200_UPDATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    return Response(
                        {
                            "error": format_service_provider_serializer_errors(
                                serializer=serializer
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            {
                                "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_UPDATION_ERROR} {err_message}"
                            },
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        except Exception as e:
            return Response(
                {
                    {
                        "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_UPDATION_ERROR} {str(e)}"
                    },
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
                additional_optional_keys=SERVICE_PROVIDER_REQUIRED_KEYS
                | SERVICE_PROVIDER_OPTIONAL_KEYS,
                partial=True,
                user_type=UserTypes.SERVICE_PROVIDER,
            )

            shifts = []

            media_urls_json = data.get("media_urls", None)
            effective_date = post_data.get("effective_date", None)
            if "shifts" in post_data:
                shifts = (
                    json.loads(post_data.get("shifts", []))
                    if isinstance(post_data.get("shifts", []), str)
                    else post_data.get("shifts", [])
                )

            if bool(effective_date) != bool(shifts):
                raise ValidationError(
                    "Effective date and shifts must be provided together."
                )

            if shifts != []:
                post_data.pop("shifts")
                post_data["shifts"] = json.dumps(shifts)

            instance = self.get_object()
            previous_skill_ids = None
            set_skills = False
            set_shifts = False
            if "skills" in post_data:
                set_skills = True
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

            serializer = ServiceProviderSerializer(
                instance, data=post_data, partial=True
            )
            if serializer.is_valid():
                serializer.update(instance, validated_data=post_data, partial=True)
                service_provider = serializer.instance

                if media_urls_json:
                    delete_media_of_employee(obj=service_provider)
                    user = get_user_from_token(request)
                    save_media_for_employee(
                        media_urls_json=media_urls_json,
                        obj=service_provider,
                        user=user,
                    )
                if post_data.get("status", None) in [
                    UserStatus.OFF_BOARDED.value,
                    UserStatus.INACTIVE.value,
                ]:
                    update_slots_and_upcoming_jobs_of_offboarded_employees.delay(
                        user_id=serializer.instance.id
                    )
                if post_data.get("status", None) == UserStatus.ACTIVE.value:
                    append_employee_in_associated_slots.delay(serializer.instance.id)
                if post_data.get("status", None) not in [
                    UserStatus.OFF_BOARDED.value,
                    UserStatus.INACTIVE.value,
                ] and (
                    (effective_date and post_data["shifts"])
                    or post_data.get("workload_limit", None)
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
                        "details": ServiceProviderResponse.SERVICE_PROVIDER_200_UPDATION_PARTIALLY,
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {
                    "error": format_service_provider_serializer_errors(
                        serializer=serializer
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_PARTIAL_UPDATION_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-info",
    )
    def update_info(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if not request.data:
                raise Exception(
                    "You must update either first name, last name, or phone number."
                )

            validate_request_keys(
                request_data=request.data,
                optional_keys=[
                    "phone_number",
                    "first_name",
                    "last_name",
                ],
            )

            first_name = request.data.get("first_name", None)
            if first_name is not None and not first_name.strip():
                raise Exception("First name cannot be empty.")

            last_name = request.data.get("last_name", None)
            if last_name is not None and not last_name.strip():
                raise Exception("Last name cannot be empty.")

            phone_number = request.data.get("phone_number", None)
            if phone_number:
                if instance.phone_number == phone_number:
                    raise Exception(
                        "The provided phone number matches the existing one."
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
                                "details": ServiceProviderResponse.SERVICE_PROVIDER_200_UPDATION_PARTIALLY.value,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(
                            format_service_provider_serializer_errors(serializer)
                        )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_PARTIAL_UPDATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ServiceProviderResponse.SERVICE_PROVIDER_400_PARTIAL_UPDATION_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["post"],
        url_path="bulk-create-serviceproviders",
        url_name="bulk-create-serviceproviders",
        parser_classes=[MultiPartParser],
    )
    def bulk_create_serviceproviders(self, request, *args, **kwargs):
        """
        Handles bulk service provider creation via CSV/XLS/XLSX upload.
        """
        try:
            sheet_file = request.FILES.get("sheet")
            if not sheet_file:
                return Response(
                    {"detail": "Sheet file is required"},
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

            task = process_service_provider_csv_worker.delay(file_path)

            return Response(
                {
                    "details": "Bulk service provider creation initiated",
                    "data": {"task_id": task.id},
                },
                status=status.HTTP_202_ACCEPTED,
            )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
