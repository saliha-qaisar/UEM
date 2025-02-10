from datetime import datetime
import json
import os
import urllib.parse
import json


from django.core.cache import cache
from rest_framework.parsers import MultiPartParser
from django.shortcuts import redirect, render
from django.forms import ValidationError
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from jobs.utils.calendar_utility import create_calendar_for_employee
from jobs.utils.shift_utility import (
    add_shifts_for_effective_date,
    convert_shifts_to_24_hour_format,
    check_overlap_shifts,
    update_shifts_for_effective_date,
)
from users.authentications import UserLoggedInAuthentication
from users.constants import EMPLOYEE_PUBLIC_ACTIONS
from users.enums import GeneralActions
from users.models import Employee
from users.permissions import (
    CustomUserPermission,
    IsEmployeeActive,
    CanUpdateOrDeleteEmployee,
    CanCreateOrViewAllEmployee,
)
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer
from users.utils import (
    decode_token,
    generate_auth_link,
    send_phone_otp,
    get_user_or_404,
    send_auth_link,
    generate_and_cached_otp,
    format_serializer_errors,
)
from users.utils.celery_utils import process_csv_worker
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter
from users.filter_sets import EmployeeFilter

load_dotenv(override=True)


OTP_ATTEMPT_LIMIT = int(os.getenv("OTP_ATTEMPT_LIMIT"))
OTP_BLOCK_TIME = int(os.getenv("OTP_BLOCK_TIME"))


def validate_employee_request(request):
    if request.get("skills", []) == []:
        raise ValidationError("Please select atleast one skill.")
    if request.get("effective_date", None) == None:
        raise ValidationError("Effective date is required.")
    effective_date = request["effective_date"]

    if request.get("shifts", []) == []:
        raise ValidationError("Please Add atleast one shift.")
    else:
        shifts = json.loads(request["shifts"])
        try:
            check_overlap_shifts(shifts)

        except ValidationError as e:
            raise e

    effective_date = datetime.strptime(effective_date, "%Y-%m-%d")
    if effective_date < datetime.now():
        raise ValidationError("Effective date cannot be in the past.")


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["first_name", "last_name", "phone_number", "iqama_number"]
    filterset_class = EmployeeFilter

    def get_permissions(self):
        if self.action in EMPLOYEE_PUBLIC_ACTIONS:
            return []
        if self.action in [GeneralActions.Login]:
            return [IsEmployeeActive()]
        if self.action in [
            GeneralActions.Retrieve,
            GeneralActions.List,
            GeneralActions.CREATE,
        ]:
            return [IsAuthenticated(), CanCreateOrViewAllEmployee()]
        elif self.action in [
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.UPDATE,
            GeneralActions.DESTROY,
        ]:
            return [IsAuthenticated(), CanUpdateOrDeleteEmployee()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            post_data = request.POST.copy()
            validate_employee_request(post_data)

            shifts_string = post_data["shifts"]
            post_data.pop("shifts")
            if shifts_string:
                shifts_dict = json.loads(shifts_string)

            effective_date = post_data["effective_date"]
            effective_date = datetime.strptime(effective_date, "%Y-%m-%d")
            post_data["profile_picture"] = request.FILES.get("profile_picture", None)

            serializer = EmployeeRegistrationSerializer(data=post_data)
            if serializer.is_valid():
                employee = serializer.save()

                create_calendar_for_employee(employee, month=effective_date.month)
                try:
                    shifts_con = convert_shifts_to_24_hour_format(
                        shifts_dict=shifts_dict
                    )
                    add_shifts_for_effective_date(employee, effective_date, shifts_con)
                except Exception as e:
                    employee.delete()
                    return Response(
                        {
                            "error": f"An error occurred while creating the employee account.{str(e)}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                auth_link = generate_auth_link(employee)
                if os.environ.get("ENVIRONMENT") == "production":

                    send_auth_link(employee.phone_number, auth_link)

                    return Response(
                        {
                            "details": "Employee account created successfully. Authentication link has been sent.",
                            "data": serializer.data,
                        },
                        status=status.HTTP_201_CREATED,
                    )
                else:

                    return Response(
                        {
                            "details": "Employee account created successfully.",
                            "data": serializer.data,
                            "auth_link": auth_link,
                        },
                        status=status.HTTP_201_CREATED,
                    )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except (
            ValueError,
            TypeError,
            KeyError,
            Exception,
            AttributeError,
            ValidationError,
        ) as e:

            employee.delete()
            return Response(
                {
                    "error": f"An error occurred while creating the employee account.{str(e)}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        try:
            post_data = request.POST.copy()
            validate_employee_request(post_data)
            shifts_string = post_data["shifts"]
            post_data.pop("shifts")
            if shifts_string:
                shifts_dict = json.loads(shifts_string)

            effective_date = post_data["effective_date"]
            effective_date = datetime.strptime(effective_date, "%Y-%m-%d")

            instance = self.get_object()
            post_data["profile_picture"] = request.FILES.get("profile_picture", None)
            serializer = EmployeeSerializer(instance, data=post_data)
            if serializer.is_valid():
                shifts_con = convert_shifts_to_24_hour_format(shifts_dict=shifts_dict)
                update_shifts_for_effective_date(instance, effective_date, shifts_con)
                serializer.save()

                return Response(
                    {
                        "details": "Employee account updated successfully.",
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            error_messages = ""
            for field, messages in serializer.errors.items():
                for message in messages:
                    error_messages += f"""{field}: {message}
"""
            return Response(
                {"error": serializer.errors}, status=status.HTTP_400_BAD_REQUEST
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            Exception,
            AttributeError,
            ValidationError,
        ) as e:
            return Response(
                {
                    "error": f"An error occurred while updating the employee account.{str(e)}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            shifts = []
            post_data = request.POST.copy()
            effective_date = post_data.get("effective_date", None)
            shifts = post_data.get("shifts", [])
            profile_pic = request.FILES.get("profile_picture", None)
            if profile_pic != None:
                post_data["profile_picture"] = profile_pic
            if effective_date == None and shifts != []:
                raise ValidationError(
                    "Effective date is required if you want to update shifts."
                )
            if effective_date != None and shifts == []:
                raise ValidationError(
                    "Shifts are required if you want to update effective date."
                )
            if effective_date != None:
                effective_date = datetime.strptime(effective_date, "%Y-%m-%d")
                if effective_date <= datetime.now():
                    raise ValidationError("Effective date cannot be in the past.")

            if shifts != []:
                post_data.pop("shifts")
                if shifts:
                    shifts_dict = json.loads(shifts)

            instance = self.get_object()
            serializer = EmployeeSerializer(instance, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                if shifts != []:
                    shifts_con = convert_shifts_to_24_hour_format(shifts_dict=shifts)
                    update_shifts_for_effective_date(
                        instance, effective_date, shifts_con
                    )

                return Response(
                    {
                        "details": "Employee account Partially updated successfully.",
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            error_messages = ""
            for field, messages in serializer.errors.items():
                for message in messages:
                    error_messages += f"""{field}: {message}
"""
            return Response(
                {"error": serializer.errors}, status=status.HTTP_400_BAD_REQUEST
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            Exception,
            AttributeError,
            ValidationError,
        ) as e:
            return Response(
                {
                    "error": f"An error occurred while partially updating the employee account.{str(e)}",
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

            user = get_user_or_404(phone_number)

            if user.is_blocked:
                return Response(
                    {"error": "You are blocked."}, status=status.HTTP_400_BAD_REQUEST
                )

            if user:
                resend_otp = cache.get(f"resend_otp_{phone_number}")

                if resend_otp:
                    return Response(
                        {
                            "data": {"phone_number": phone_number},
                            "details": "OTP is still valid. Please use the existing OTP.",
                        },
                        status=status.HTTP_200_OK,
                    )
                if os.environ.get("ENVIRONMENT") == "production":
                    send_phone_otp.apply_async((phone_number,))

                    return Response(
                        {
                            "data": {"phone_number": phone_number},
                            "details": "OTP sent successfully.",
                        },
                        status=status.HTTP_200_OK,
                    )
                else:
                    otp = generate_and_cached_otp(phone_number)
                    return Response(
                        {
                            "data": {"phone_number": phone_number, "otp": otp},
                            "details": "OTP sent successfully.",
                        }
                    )
        except Exception as e:
            return Response(
                {
                    "error": "An error occurred during login.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="sendAuth", url_name="send-auth")
    def send_auth(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")

            if not phone_number:
                return Response(
                    {"error": "phone_number is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user = get_user_or_404(phone_number)
            auth_link = generate_auth_link(user)
            if os.getenv("ENVIRONMENT") == "production":

                send_auth_link(user.phone_number, auth_link)

                return Response(
                    {"details": "Authentication link has been sent."},
                    status=status.HTTP_200_OK,
                )
            else:
                return Response(
                    {
                        "details": "Authentication link has been sent.",
                        "data": {"auth_link": auth_link},
                    },
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            return Response(
                {
                    "error": "An error occurred while sending auth link.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="auth", url_name="auth")
    def authenticate_link(self, request, *args, **kwargs):
        token = request.query_params.get("token")
        user_agent = request.headers.get("User-Agent", "").lower()

        if not token:
            return Response(
                {"error": "Token is required."}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            payload = decode_token(token)
            employee_id = payload.get("id")
            phone_number = payload.get("phone_number")

            if not phone_number:
                return Response(
                    {"error": "phone_number is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cached_token = cache.get(f"auth_token_{employee_id}")
            if not cached_token or cached_token != token:
                return Response(
                    {"error": "Invalid or expired token."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cache.delete(f"auth_token_{employee_id}")

            if os.environ.get("ENVIRONMENT") == "production":
                send_phone_otp.apply_async((phone_number,))
                data = {"screen_name": "otp-varify", "phone_number": phone_number}
            else:
                otp = generate_and_cached_otp(phone_number)
                data = {"screen_name": "otp-varify", "phone_number": phone_number, "otp": otp}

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
                {"message": "Unsupported device."}, status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {
                    "error": "Error occurred while verifying the authentication link.",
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
                    {"detail": "Sheet file is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            allowed_extension = ".csv"
            file_extension = os.path.splitext(sheet_file.name)[1].lower()

            if file_extension != allowed_extension:
                return Response(
                    {"detail": f"Invalid file type. Allowed type: {allowed_extension}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            file_path = f"/tmp/{sheet_file.name}"
            with open(file_path, "wb") as temp_file:
                for chunk in sheet_file.chunks():
                    temp_file.write(chunk)

            task = process_csv_worker.delay(file_path)

            return Response(
                {
                    "details": "Bulk employee creation started.",
                    "data": {"task_id": task.id},
                },
                status=status.HTTP_202_ACCEPTED,
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
