import os
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from dotenv import load_dotenv
from users.models import Employee
from users.serializers import EmployeeRegistrationSerializer, EmployeeSerializer
from users.utils import send_auth_link, send_phone_otp

load_dotenv(override=True)

OTP_ATTEMPT_LIMIT = int(os.getenv("OTP_ATTEMPT_LIMIT"))
OTP_BLOCK_TIME = int(os.getenv("OTP_BLOCK_TIME"))


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer

    def create(self, request, *args, **kwargs):
        try:
            serializer = EmployeeRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                auth_link = request.build_absolute_uri(reverse('employee-otp-verify'))
                send_phone_otp(serializer.data['phone_number'])
                send_auth_link(serializer.data['phone_number'], auth_link)
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get('phone_number')

            try:
                employee = Employee.objects.get_employee_by_phone_number(phone_number)
            except Employee.DoesNotExist:
                raise NotFound("Employee not found")

            if employee:
                cached_otp = cache.get(f'otp_{phone_number}')

                if cached_otp:
                    return Response(
                        {
                            "phone_number": phone_number,
                            "message": "OTP is still valid. Please use the existing OTP.",
                        },
                        status=status.HTTP_200_OK,
                    )

                send_phone_otp.apply_async((phone_number,))

                return Response(
                    {"phone_number": phone_number, "message": "OTP send successfully"},
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=['post'], url_path='otpVerify', url_name='otp-verify')
    def otp_verify(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get('phone_number')
            otp = request.data.get('otp')

            if cache.get(f'otp_blocked_{phone_number}'):
                return Response(
                    {
                        "error": "Too many failed attempts. Please try again later or contact support."
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            cached_otp = cache.get(f'otp_{phone_number}')
            attempts = cache.get(f'otp_attempts_{phone_number}', 0)

            if cached_otp and cached_otp == otp:
                cache.delete(f'otp_attempts_{phone_number}')
                cache.delete(f'otp_blocked_{phone_number}')
                cache.delete(f'otp_{phone_number}')

                employee = Employee.objects.get_employee_by_phone_number(phone_number)
                refresh = RefreshToken.for_user(employee)

                return Response(
                    {
                        "refresh_token": str(refresh),
                        "access_token": str(refresh.access_token),
                    },
                    status=status.HTTP_200_OK,
                )

            attempts += 1
            cache.set(f'otp_attempts_{phone_number}', attempts, timeout=OTP_BLOCK_TIME)

            if attempts > OTP_ATTEMPT_LIMIT:
                cache.set(f'otp_blocked_{phone_number}', True, timeout=OTP_BLOCK_TIME)
                return Response(
                    {
                        "error": "Too many failed attempts. Please try again later or contact support."
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            return Response(
                {"error": "Invalid OTP"}, status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": "Invalid or expired token.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
