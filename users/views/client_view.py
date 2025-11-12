import os
from datetime import datetime, timedelta, timezone

from django.core.cache import cache
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from rest_framework.filters import SearchFilter

from jobs.utils import validate_request_keys

from users.decorators.module_access_decorators import require_module_access
from users.enums.user_actions import GeneralActions
from users.permissions.user_permission import Modules
from users.serializers import (
    ClientRegistrationSerializer,
    ClientSerializer,
)
from users.utils import (
    check_email_or_phone,
    encode_token,
    generate_and_cached_otp,
    reset_password_utility,
    send_email_otp,
    send_phone_otp,
    get_user_or_404,
    get_client_or_404,
    format_serializer_errors,
    clean_error_message,
)
from users.authentications import UserLoggedInAuthentication
from users.constants import CLIENT_PUBLIC_ACTIONS
from users.models import Client, UserToken
from users.permissions import (
    CustomUserPermission,
    IsClientActive,
    CanUpdateInfoOfClient,
    IsAdminOrSuperAdmin,
)
from users.enums import UserStatus, UserResponse, ClientResponse
from users.pagination import CustomPagination
from users.filter_sets import ClientFilter


RESET_PASSWORD_LIMIT = int(os.getenv("RESET_PASSWORD_LIMIT"))
RESET_PASSWORD_TIMEOUT = int(os.getenv("RESET_PASSWORD_TIMEOUT"))


@require_module_access(Modules.CLIENT)
class ClientViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["first_name", "last_name", "phone_number", "status"]
    filterset_class = ClientFilter
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in [GeneralActions.Login]:
            return [IsClientActive()]
        if self.action in CLIENT_PUBLIC_ACTIONS:
            return []
        elif self.action in [
            "update_info",
            "destroy",
        ]:
            return [IsAuthenticated(), CanUpdateInfoOfClient()]
        elif self.action in [
            "unblock_client",
        ]:
            return [IsAuthenticated(), IsAdminOrSuperAdmin()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        """
        Creates a new client account with the provided data.

        Args:
            request: The request data containing the client's information.

        Returns:
            Response: A response containing a success message if the client account is created
                successfully, otherwise a 400 error response with the error message.
        """
        with transaction.atomic():
            try:
                request.data["status"] = UserStatus.ON_BOARDED.value
                serializer = ClientRegistrationSerializer(data=request.data)
                if serializer.is_valid():
                    client = serializer.save()
                    if os.environ.get("ENVIRONMENT") == "production":
                        send_phone_otp.apply_async((str(client.phone_number),))
                        return Response(
                            {
                                "details": "OTP is sent successfully for account varification.",
                                "data": serializer.data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    else:
                        otp = generate_and_cached_otp(str(client.phone_number))
                        return Response(
                            {
                                "details": "OTP is sent successfully for account varification.",
                                "data": serializer.data,
                                "otp": otp,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                return Response(
                    {"error": format_serializer_errors(serializer=serializer)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            except Exception as e:
                transaction.set_rollback(True)
                err_message = clean_error_message(e)
                return Response(
                    {
                        "error": f"An error occurred while creating the client account. {err_message}"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

    def partial_update(self, request, *args, **kwargs):
        """
        Updates client account with the provided data.

        Args:
            request: The request data containing the client's information.

        Returns:
            Response: A response containing a success message if the client account is created
                successfully, otherwise a 400 error response with the error message.
        """
        with transaction.atomic():
            try:
                instance = self.get_object()

                allowed_fields = ["first_name", "last_name", "phone_number", "status"]
                data_to_update = {
                    field: request.data.get(field)
                    for field in allowed_fields
                    if field in request.data
                }

                for field, value in data_to_update.items():
                    setattr(instance, field, value)
                serializer = ClientSerializer(
                    instance, data=data_to_update, partial=True
                )

                if serializer.is_valid():
                    client = serializer.save()
                    if client.status == UserStatus.INACTIVE.value:
                        UserToken.objects.filter(user=client).delete()
                    return Response(
                        {
                            "details": "Client is Successfully updated",
                            "data": serializer.data,
                        },
                        status=status.HTTP_201_CREATED,
                    )
                return Response(
                    {"error": format_serializer_errors(serializer=serializer)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            except Exception as e:
                transaction.set_rollback(True)
                err_message = clean_error_message(e)
                return Response(
                    {
                        "error": f"An error occurred while updating the client account. {err_message}"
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
                    "first_name",
                    "last_name",
                    "phone_number",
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
                        instance, data=request.data, partial=True
                    )

                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": "Your profile has been successfully updated.",
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"An error occurred while updating the client account. {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"An error occurred while updating the client account. {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="login", url_name="login")
    def login(self, request, *args, **kwargs):
        try:
            phone_number = request.data.get("phone_number")

            user = get_client_or_404(phone_number)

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

                if os.getenv("ENVIRONMENT") == "production":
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
            err_message = clean_error_message(e)
            return Response(
                {
                    "error": f"{UserResponse.USER_400_LOGIN_ERROR} {err_message}",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["post"],
        url_path="forget-password-request",
        url_name="forget-password-request",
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
            email_or_phone = request.data.get("username")
            reset_attempts_key = f"reset_attempts_{email_or_phone}"

            attempts = cache.get(reset_attempts_key, 0)

            if attempts >= RESET_PASSWORD_LIMIT:
                return Response(
                    {"error": UserResponse.USER_429_TOO_MANY_REQUESTS},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            cache.set(reset_attempts_key, attempts + 1, RESET_PASSWORD_TIMEOUT)

            try:
                client = Client.objects.get_client_by_email_or_phone(email_or_phone)
            except Client.DoesNotExist:
                raise NotFound(UserResponse.USER_404_NOT_FOUND)

            if client:
                cached_otp = cache.get(f"otp_{email_or_phone}")
                if cached_otp:
                    return Response(
                        {
                            "details": UserResponse.USER_200_EXISTING_OTP,
                            "data": client,
                        },
                        status=status.HTTP_200_OK,
                    )

                input_type = check_email_or_phone(email_or_phone)

                if input_type == "email":
                    otp = generate_and_cached_otp(email_or_phone)
                    send_email_otp(email_or_phone, otp)

                elif input_type == "phone":
                    send_phone_otp.apply_async((email_or_phone,))

                return Response(
                    {"details": UserResponse.USER_200_OTP_SENT, "data": client},
                    status=status.HTTP_200_OK,
                )

        except Exception as e:
            err_message = clean_error_message(e)
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["post"],
        url_path="forget-password-otp-verify",
        url_name="forget-password-otp-verify",
    )
    def forget_password_otp_verify(self, request, *args, **kwargs):
        """
        Verifies the OTP for the given client and returns an access token.

        Args:
            request: The request data containing the username and OTP.

        Returns:
            Response: A response containing the access token if the OTP is valid, otherwise a 400 error response.
        """
        try:
            email_or_phone = request.data.get("username")
            otp = request.data.get("otp")
            cached_otp = cache.get(f"otp_{email_or_phone}")

            if cached_otp and cached_otp == otp:
                client = Client.objects.get_client_by_email_or_phone(email_or_phone)

                payload = {
                    "id": client.id,
                    "user": email_or_phone,
                    "type": "password_reset",
                    "exp": datetime.now(tz=timezone.utc) + timedelta(hours=1),
                }
                reset_token = encode_token(payload)

                cache_key = f"reset_token_{reset_token}"
                cache.set(cache_key, reset_token, timeout=3600)

                return Response(
                    {
                        "data": {
                            "reset_token": reset_token,
                        },
                        "details": UserResponse.USER_200_OTP_VERIFIED,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": UserResponse.USER_401_INVALID_OTP},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except Exception as e:

            return Response(
                {"error": UserResponse.USER_401_INVALID_TOKEN},
                status=status.HTTP_401_UNAUTHORIZED,
            )

    @action(detail=False, methods=["post"], url_path="reset-password")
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
        token = request.headers.get("Reset-Password-Token")
        new_password = request.data.get("new_password")
        confirm_password = request.data.get("confirm_password")

        return reset_password_utility(token, new_password, confirm_password, Client)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()

            with transaction.atomic():
                instance.is_blocked = True
                instance.save()
                return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="unblock-client",
    )
    def unblock_client(self, request, *args, **kwargs):
        try:
            instance = self.get_object()

            with transaction.atomic():
                instance.is_blocked = False
                instance.save()
                return Response(
                    {"details": UserResponse.USER_200_UNBLOCK},
                    status=status.HTTP_200_OK,
                )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )
