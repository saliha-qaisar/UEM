import os

from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from users.utils import (
    authenticate_and_generate_token,
    activate_user,
    get_user_or_404,
)

load_dotenv()

TOKEN_TIMEOUT = int(os.getenv("TOKEN_TIMEOUT"))
OTP_ATTEMPT_LIMIT = int(os.getenv("OTP_ATTEMPT_LIMIT"))
OTP_BLOCK_TIME = int(os.getenv("OTP_BLOCK_TIME"))


class OtpViewSet(viewsets.ViewSet):
    @action(detail=False, methods=["post"], url_path="OtpVerify", url_name="otp-verify")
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

                user = get_user_or_404(phone_number)

                activate_user(user)
                access_token = authenticate_and_generate_token(user)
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
