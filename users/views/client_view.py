import os
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework.exceptions import NotFound
from users.models import BaseUser, Client
from rest_framework_simplejwt.tokens import RefreshToken
from django.core.cache import cache
from users.serializers import (
    ClientRegistrationSerializer,
    ClientSerializer,
    ClientTokenObtainPairSerializer,
)
from users.utils import (
    generate_and_cached_otp,
    send_phone_otp,
    check_email_or_phone,
    send_email_otp,
)

RESET_PASSWORD_LIMIT = int(os.getenv("RESET_PASSWORD_LIMIT"))
RESET_PASSWORD_TIMEOUT = int(os.getenv("RESET_PASSWORD_TIMEOUT"))


class ClientViewSet(viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer

    def create(self, request, *args, **kwargs):
        """
        Creates a new client account with the provided data.

        Args:
            request: The request data containing the client's information.

        Returns:
            Response: A response containing a success message if the client account is created
                successfully, otherwise a 400 error response with the error message.
        """
        try:
            serializer = ClientRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(
                    {"message": "Client account created."},
                    status=status.HTTP_201_CREATED,
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        """
        Authenticates a client account and returns an access token.

        Args:
            request: The request data containing the client's username and password.

        Returns:
            Response: A response containing the access token if the authentication is successful,
                otherwise a 400 error response with the error message.
        """
        try:
            serializer = ClientTokenObtainPairSerializer(data=request.data)
            if serializer.is_valid(raise_exception=True):
                return Response(serializer.validated_data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=['post'],
        url_path='forget-password-request',
        url_name='forget-password-request',
    )
    def forget_password_request(self, request, *args, **kwargs):
        """
        Handles the forget password request by sending an OTP to the user's email or phone number.

        Args:
            request: The request object containing the 'username' field, which can be an email or phone number.

        Returns:
            Response: A response indicating whether the OTP was sent successfully or if it is still valid.
                    Returns a 400 error response in case of an exception.

        Raises:
            NotFound: If the client with the given email or phone number is not found.
        """
        try:
            email_or_phone = request.data.get('username')
            reset_attempts_key = f"reset_attempts_{email_or_phone}"

            attempts = cache.get(reset_attempts_key, 0)

            if attempts >= RESET_PASSWORD_LIMIT:
                return Response(
                    {
                        "error": "Too many reset attempts. Please try again after 15 minutes."
                    },
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            cache.set(reset_attempts_key, attempts + 1, RESET_PASSWORD_TIMEOUT)

            try:
                client = Client.objects.get_client_by_email_or_phone(email_or_phone)
            except Client.DoesNotExist:
                raise NotFound("Client not found")

            if client:
                cached_otp = cache.get(f'otp_{email_or_phone}')
                if cached_otp:
                    return Response(
                        {
                            "username": email_or_phone,
                            "message": "OTP is still valid. Please use the existing OTP.",
                        },
                        status=status.HTTP_200_OK,
                    )

                otp = generate_and_cached_otp(email_or_phone)
                input_type = check_email_or_phone(email_or_phone)

                if input_type == "email":
                    send_email_otp(email_or_phone, otp)

                elif input_type == "phone":
                    send_phone_otp(email_or_phone, otp)

                return Response(
                    {"username": email_or_phone, "message": "OTP send successfully"},
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=['post'],
        url_path='forget-password-otp-verify',
        url_name='forget-password-otp-verify',
    )
    def otp_verify(self, request, *args, **kwargs):
        """
        Verifies the OTP for the given client and returns an access token.

        Args:
            request: The request data containing the username and OTP.

        Returns:
            Response: A response containing the access token if the OTP is valid, otherwise a 400 error response.
        """
        try:
            email_or_phone = request.data.get('username')
            otp = request.data.get('otp')
            cached_otp = cache.get(f'otp_{email_or_phone}')

            if cached_otp and cached_otp == otp:
                client = Client.objects.get_client_by_email_or_phone(email_or_phone)
                reset_token = RefreshToken.for_user(client)
                reset_token["type"] = "password_reset"

                token_str = str(reset_token.access_token)
                refresh = RefreshToken.for_user(client)
                return Response(
                    {
                        "reset_token": token_str,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": "Invalid OTP"}, status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": "Invalid or expired token.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=['post'], url_path='reset-password')
    def reset_password(self, request, *args, **kwargs):
        """
        Resets a coordinator's password.

        Args:
            request: The request object.

        Returns:
            Response: A response object with a JSON payload containing a message
                about the password reset.

        Raises:
            Response: A response object with a JSON payload containing an error
                message if the token is invalid or expired, the password and
                confirm password do not match, or the user is not found.
        """
        token = request.data.get("token")
        new_password = request.data.get("new_password")
        confirm_password = request.data.get("confirm_password")

        if not token:
            return Response(
                {"error": "Token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if new_password != confirm_password:
            return Response(
                {"error": "Passwords do not match."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            decoded_token = AccessToken(token)

            if decoded_token["type"] != "password_reset":
                return Response(
                    {"error": "Invalid token type."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user_id = decoded_token["user_id"]

            user = BaseUser.objects.get(pk=user_id)

        except TokenError:
            return Response(
                {"error": "Invalid or expired reset link."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except BaseUser.DoesNotExist:
            return Response(
                {"error": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        user.set_password(new_password)
        user.save()

        return Response(
            {
                "message": "Password reset successfully. You can now log in with the new password."
            },
            status=status.HTTP_200_OK,
        )
