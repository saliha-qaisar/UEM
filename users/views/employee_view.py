import json
import os
import urllib.parse

from django.core.cache import cache
from django.shortcuts import redirect, render
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.authentications import UserLoggedInAuthentication
from users.constants import EMPLOYEE_PUBLIC_ACTIONS
from users.enums import GeneralActions
from users.models import Employee
from users.permissions import (
    CustomUserPermission,
    IsEmployeeActive,
    CanViewOffboardedEmployee,
    CanUpdateOrDeleteEmployee,
    CanCreateOrViewAllEmployee,
)
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer
from users.utils import (
    authenticate_and_generate_token,
    decode_token,
    generate_auth_link,
    send_phone_otp,
    activate_user,
)
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter

load_dotenv(override=True)


OTP_ATTEMPT_LIMIT = int(os.getenv("OTP_ATTEMPT_LIMIT"))
OTP_BLOCK_TIME = int(os.getenv("OTP_BLOCK_TIME"))


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["first_name", "last_name", "phone_number"]
    filterset_fields = ["is_active", "is_blocked", "status"]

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
            return [CanCreateOrViewAllEmployee()]
        elif self.action in [
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.UPDATE,
            GeneralActions.DESTROY,
        ]:
            return [CanUpdateOrDeleteEmployee()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            serializer = EmployeeRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                employee = serializer.save()
                generate_auth_link(employee)
                return Response(
                    {
                        "details": "Employee account created successfully. Authentication link has been sent."
                    },
                    status=status.HTTP_201_CREATED,
                )
            return Response(
                {"error": "Validation failed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {
                    "error": "An error occurred while creating the employee account.",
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
                            "data": {"phone_number": phone_number},
                            "details": "OTP is still valid. Please use the existing OTP.",
                        },
                        status=status.HTTP_200_OK,
                    )

                send_phone_otp.apply_async((phone_number,))

                return Response(
                    {
                        "data": {"phone_number": phone_number},
                        "details": "OTP sent successfully.",
                    },
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            return Response(
                {
                    "error": "An error occurred during login.",
                },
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
                activate_user(employee)
                access_token = authenticate_and_generate_token(employee)
                return Response(
                    {
                        "data": {"access_token": str(access_token)},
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
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="sendAuth", url_name="send-auth")
    def send_auth(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")

            if not phone_number:
                return Response(
                    {"error": "phone_number is required"}, status=status.HTTP_400_BAD_REQUEST
                )

            try:
                employee = Employee.objects.get_employee_by_phone_number(
                    phone_number
                )
            except Employee.DoesNotExist:
                return Response(
                    {"error": "No employee found with this phone number."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            generate_auth_link(employee)
            return Response(
                {
                    "details": "Authentication link has been sent."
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

    @action(detail=False, methods=["get"], url_path="auth", url_name="auth")
    def authenticate_link(self, request, *args, **kwargs):
        token = request.query_params.get("token")
        user_agent = request.headers.get('User-Agent', '').lower()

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
                    {"error": "phone_number is required"}, status=status.HTTP_400_BAD_REQUEST
                )

            cached_token = cache.get(f"auth_token_{employee_id}")
            if not cached_token or cached_token != token:
                return Response(
                    {"error": "Invalid or expired token."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cache.delete(f"auth_token_{employee_id}")

            send_phone_otp.apply_async((phone_number,))
            data = {
                "screen_name": "otp-varify",
                "phone_number": phone_number
            }

            encoded_data = urllib.parse.quote(json.dumps(data))

            if 'iphone' in user_agent or 'ipad' in user_agent:
                return redirect('https://apps.apple.com/us/app/meem-client-app/idYOUR_APP_ID')

            elif 'android' in user_agent:
                return render(request, "auth_redirect.html", {"encoded_data": encoded_data})

            return Response({"message": "Unsupported device."}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {
                    "error": "Error occurred while verifying the authentication link.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
