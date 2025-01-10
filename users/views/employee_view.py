from rest_framework import generics
from users.models import Employee
from users.serializers import EmployeeRegistrationSerializer
from django.core.cache import cache
import pyotp
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken


class EmployeeRegistrationView(generics.CreateAPIView):
    queryset = Employee.objects.all()
    serializer_class = EmployeeRegistrationSerializer


class EmployeeOTPLoginView(generics.GenericAPIView):
    def post(self, request, *args, **kwargs):
        phone_number = request.data.get("phone_number")
        employee = Employee.objects.filter(phone_number=phone_number).first()

        if employee:
            otp = pyotp.TOTP("base32secret3232").now()
            cache.set(f"otp_{phone_number}", otp, timeout=300)
            print(f"OTP for {phone_number}: {otp}")
            return Response(
                {"message": "OTP sent successfully"}, status=status.HTTP_200_OK
            )

        return Response(
            {"error": "Employee not found"}, status=status.HTTP_404_NOT_FOUND
        )


class EmployeeOTPVerifyView(generics.GenericAPIView):
    def post(self, request, *args, **kwargs):
        phone_number = request.data.get("phone_number")
        otp = request.data.get("otp")
        cached_otp = cache.get(f"otp_{phone_number}")

        if cached_otp and cached_otp == otp:
            employee = Employee.objects.filter(phone_number=phone_number).first()
            refresh = RefreshToken.for_user(employee)
            return Response(
                {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
                status=status.HTTP_200_OK,
            )

        return Response({"error": "Invalid OTP"}, status=status.HTTP_400_BAD_REQUEST)
