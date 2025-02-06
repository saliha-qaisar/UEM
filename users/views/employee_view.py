import os
from datetime import datetime, timedelta, timezone

from django.core.cache import cache
from rest_framework.parsers import MultiPartParser
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.authentications import UserLoggedInAuthentication
from users.constants import EMPLOYEE_PUBLIC_ACTIONS
from users.models import Employee
from users.permissions import CustomUserPermission
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer
from users.utils import (
    authenticate_and_generate_token,
    decode_token,
    encode_token,
    send_auth_link,
    send_phone_otp,
)
from users.utils.celery_utils import process_csv_worker


load_dotenv(override=True)


OTP_ATTEMPT_LIMIT = int(os.getenv("OTP_ATTEMPT_LIMIT"))
OTP_BLOCK_TIME = int(os.getenv("OTP_BLOCK_TIME"))
TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")
EMPLOYEE_AUTH_URL = os.getenv("EMPLOYEE_AUTH_URL")
EMPLOYEE_AUTH_TOKEN_TIMEOUT = os.getenv("EMPLOYEE_AUTH_TOKEN_TIMEOUT")
EMPLOYEE_AUTH_URL_TIMEOUT = os.getenv("EMPLOYEE_AUTH_URL_TIMEOUT")


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer
    # authentication_classes = [UserLoggedInAuthentication]
    # permission_classes = [IsAuthenticated, CustomUserPermission]

    def get_permissions(self):
        if self.action in EMPLOYEE_PUBLIC_ACTIONS:
            return []
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            serializer = EmployeeRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                employee = serializer.save()
                payload = {
                    "id": employee.id,
                    "phone_number": str(employee.phone_number),
                    "exp": datetime.now(tz=timezone.utc)
                    + timedelta(hours=int(EMPLOYEE_AUTH_TOKEN_TIMEOUT)),
                }
                token = encode_token(payload)
                cache.set(
                    f"auth_token_{employee.id}",
                    str(token),
                    timeout=int(EMPLOYEE_AUTH_URL_TIMEOUT),
                )
                auth_link = f"{EMPLOYEE_AUTH_URL}?token={str(token)}"
                send_auth_link(serializer.data["phone_number"], auth_link)
                return Response(
                    {
                        "details": "Employee account created successfully. Authentication link has been sent."
                    },
                    status=status.HTTP_201_CREATED,
                )
            return Response(
                {"error": "Validation failed.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {
                    "error": "An error occurred while creating the employee account.",
                    "details": str(e),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="login", url_name="login")
    def login(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")

            try:
                employee = Employee.objects.get_employee_by_phone_number(phone_number)
            except Employee.DoesNotExist:
                return Response(
                    {"error": "No employee found with this phone number."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if employee.is_blocked:
                return Response(
                    {"error": "You are blocked."}, status=status.HTTP_400_BAD_REQUEST
                )

            if employee:
                resend_otp = cache.get(f"resend_otp_{phone_number}")

                if resend_otp:
                    return Response(
                        {
                            "phone_number": phone_number,
                            "details": "OTP is still valid. Please use the existing OTP.",
                        },
                        status=status.HTTP_200_OK,
                    )

                send_phone_otp.apply_async((phone_number,))

                return Response(
                    {"phone_number": phone_number, "details": "OTP sent successfully."},
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            return Response(
                {"error": "An error occurred during login.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="otpVerify", url_name="otp-verify")
    def otp_verify(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")
            otp = request.data.get("otp")

            if cache.get(f"otp_blocked_{phone_number}"):
                return Response(
                    {
                        "error": "Too many failed attempts. Please try again later or contact support."
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            cached_otp = cache.get(f"otp_{phone_number}")
            attempts = cache.get(f"otp_attempts_{phone_number}", 0)

            if cached_otp and cached_otp == otp:
                cache.delete(f"otp_attempts_{phone_number}")
                cache.delete(f"otp_blocked_{phone_number}")
                cache.delete(f"otp_{phone_number}")
                cache.delete(f"resend_otp_{phone_number}")

                try:
                    employee = Employee.objects.get_employee_by_phone_number(
                        phone_number
                    )
                except Employee.DoesNotExist:
                    return Response(
                        {"error": "No employee found with this phone number."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                access_token = authenticate_and_generate_token(employee)
                return Response(
                    {
                        "access_token": str(access_token),
                        "details": "OTP verified successfully. You are now logged in.",
                    },
                    status=status.HTTP_200_OK,
                )

            attempts += 1
            cache.set(f"otp_attempts_{phone_number}", attempts, timeout=OTP_BLOCK_TIME)

            if attempts > OTP_ATTEMPT_LIMIT:
                cache.set(f"otp_blocked_{phone_number}", True, timeout=OTP_BLOCK_TIME)
                return Response(
                    {
                        "error": "Too many failed attempts. Please try again later or contact support."
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response(
                {"error": "Invalid OTP. Please try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {
                    "error": "An error occurred while verifying the OTP.",
                    "details": str(e),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="auth", url_name="auth")
    def authenticate_link(self, request, *args, **kwargs):
        token = request.query_params.get("token")
        if not token:
            return Response(
                {"error": "Token is required."}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            payload = decode_token(token)
            employee_id = payload.get("id")
            phone_number = payload.get("phone_number")

            cached_token = cache.get(f"auth_token_{employee_id}")
            if not cached_token or cached_token != token:
                return Response(
                    {"error": "Invalid or expired token."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cache.delete(f"auth_token_{employee_id}")

            send_phone_otp.apply_async((phone_number,))

            return Response(
                {"phone_number": phone_number, "details": "OTP sent successfully"},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {
                    "error": "Error occurred while verifying the authentication link.",
                    "details": str(e),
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
