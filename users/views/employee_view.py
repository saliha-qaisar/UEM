from rest_framework import viewsets, status
from users.models import Employee
from users.serializers import EmployeeSerializer, EmployeeRegistrationSerializer, EmployeeLoginSerializer
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken
from django.core.cache import cache
from django.urls import reverse
from users.utils import send_auth_link


class EmployeeViewSet(viewsets.ModelViewSet):
    queryset = Employee.objects.all()
    serializer_class = EmployeeSerializer


    def create(self, request, *args, **kwargs):
        serializer = EmployeeRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            employee = serializer.save()
            token = RefreshToken.for_user(employee).access_token
            auth_link = request.build_absolute_uri(reverse('employee-auth')) + f"?token={str(token)}"
            send_auth_link(serializer.data['phone_number'], auth_link)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        serializer = EmployeeLoginSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            return Response(serializer.validated_data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @action(detail=False, methods=['post'], url_path='otpVerify', url_name='otp-verify')
    def otp_verify(self, request, *args, **kwargs):
        phone_number = request.data.get('phone_number')
        otp = request.data.get('otp')
        cached_otp = cache.get(f'otp_{phone_number}')

        if cached_otp and cached_otp == otp:
            employee = Employee.objects.get(phone_number=phone_number)
            refresh = RefreshToken.for_user(employee)
            return Response(
                {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
                status=status.HTTP_200_OK,
            )

        return Response({"error": "Invalid OTP"}, status=status.HTTP_400_BAD_REQUEST)


    @action(detail=False, methods=['get'], url_path='auth', url_name='auth')
    def authenticate_link(self, request, *args, **kwargs):
        token = request.query_params.get('token')
        if not token:
            return Response({"error": "Token is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = AccessToken(token)
            employee_id = payload.get("user_id")
            employee = Employee.objects.get(id=employee_id)

            refresh = RefreshToken.for_user(employee)
            return Response(
                {"refresh": str(refresh), "access": str(refresh.access_token)},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response({"error": "Invalid or expired token."}, status=status.HTTP_400_BAD_REQUEST)

