import os
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework.filters import SearchFilter
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError


from users.authentications import UserLoggedInAuthentication
from users.constants import COORDINATOR_PUBLIC_ACTIONS
from users.decorators.module_access_decorators import require_module_access
from users.enums import UserStatus, CoordinatorResponse, UserResponse

from users.models import Coordinator, UserToken

from users.enums import GeneralActions
from users.serializers import (
    CoordinatorRegistrationSerializer,
    CoordinatorSerializer,
    CoordinatorTokenObtainPairSerializer,
)
from users.utils import (
    encode_token,
    reset_password_utility,
    reset_password,
    send_password_reset_email,
    format_serializer_errors,
    clean_error_message,
    send_password__email,
)
from users.filter_sets import CoordinatorFilter

from users.permissions.user_permission import Modules
from users.permissions import (
    CustomUserPermission,
    CanCreateOrViewAllCoordinator,
    IsCoordinatorActive,
)
from users.pagination import CustomPagination

from jobs.utils.request_utility import validate_request_keys


load_dotenv()

RESET_PASSWORD_LINK_EXPIRY = int(os.getenv("RESET_PASSWORD_LINK_EXPIRY"))


@require_module_access(Modules.COORDINATOR)
class CoordinatorViewSet(viewsets.ModelViewSet):
    queryset = Coordinator.objects.all()
    serializer_class = CoordinatorSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = [
        "first_name",
        "last_name",
        "phone_number",
        "designation__name",
        "email",
    ]
    filterset_class = CoordinatorFilter
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in COORDINATOR_PUBLIC_ACTIONS:
            return []
        if self.action in [GeneralActions.Login]:
            return [IsCoordinatorActive()]
        if self.action in [
            GeneralActions.Retrieve,
            GeneralActions.List,
            GeneralActions.CREATE,
        ]:
            return [CanCreateOrViewAllCoordinator()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        with transaction.atomic():
            try:
                password = request.data["password"]
                request.data["status"] = UserStatus.ACTIVE.value
                serializer = CoordinatorRegistrationSerializer(data=request.data)
                if serializer.is_valid():
                    serializer.save()

                    send_password__email.delay(
                        subject="Your Meem Account Credentials",
                        email=request.data["email"],
                        password=password,
                        html_page="account_creation",
                    )
                    return Response(
                        {
                            "details": CoordinatorResponse.COORDINATOR_201_CREATION,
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
                err_message = clean_error_message(str(e))
                return Response(
                    {
                        "error": f"{CoordinatorResponse.COORDINATOR_400_CREATION_ERROR} {err_message}",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

    def partial_update(self, request, *args, **kwargs):
        try:
            coordinator = self.get_object()
            validate_request_keys(
                request.data,
                optional_keys=[
                    "first_name",
                    "last_name",
                    "designation",
                    "email",
                    "phone_number",
                ],
            )

            serializer = self.get_serializer(
                coordinator, data=request.data, partial=True
            )
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="login", url_name="login")
    def login(self, request, *args, **kwargs):
        serializer = CoordinatorTokenObtainPairSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except ValidationError:
            return Response(
                {"error": UserResponse.USER_400_BAD_REQUEST},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except Exception as e:
            return Response(
                {
                    "error": UserResponse.USER_400_BAD_REQUEST,
                    "details": str(e),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "details": UserResponse.USER_200_LOGIN_SUCCESSFUL,
                "data": serializer.validated_data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="forgot-password-link")
    def forgot_password_link(self, request, *args, **kwargs):
        """
        Sends a password reset link to the coordinator's email.

        This action endpoint generates a password reset token for the coordinator
        associated with the provided email address. The reset link, which includes
        the token, is sent to the coordinator's email. The token is valid for 1 hour.

        Args:
            request: The request object containing the coordinator's email.

        Returns:
            Response: A response object with a JSON payload containing a success message
            if the email is sent successfully, or an error message if the email is not found.
        """
        email = request.data.get("username")
        try:
            coordinator = Coordinator.objects.get(email=email)
        except Coordinator.DoesNotExist:
            return Response(
                {"error": UserResponse.USER_404_NOT_FOUND},
                status=status.HTTP_404_NOT_FOUND,
            )
        payload = {
            "id": coordinator.id,
            "user": email,
            "type": "password_reset",
            "exp": datetime.now(tz=timezone.utc) + timedelta(hours=1),
        }
        token_str = encode_token(payload)

        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token_str}/"

        send_password_reset_email(email, reset_url)
        cache_key = f"reset_token_{token_str}"
        cache.set(cache_key, token_str, timeout=3600)
        return Response(
            {"details": UserResponse.USER_200_RESET_PASSWORD_LINK_SENT},
            status=status.HTTP_200_OK,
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

        return reset_password_utility(
            token, new_password, confirm_password, Coordinator
        )

    @action(detail=True, methods=["patch"], url_path="reset-password-manually")
    def reset_password_manually(self, request, pk=None):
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
                confirm password do not match, or the user s not found.
        """
        try:
            user = self.get_object()
            from django.contrib.auth.password_validation import validate_password
            from django.core.exceptions import ValidationError

            new_password = request.data.get("new_password")
            confirm_password = request.data.get("confirm_password")
            validate_password(new_password, user)

            return reset_password(user, new_password, confirm_password, Coordinator)
        except ValidationError as e:
            return Response(
                {"error": list(e.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            return Response(
                {"error": f"Invalid Password Reset.{e}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=["patch"], url_path="toggle-status")
    def toggle_status(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    instance = self.get_object()
                    new_status = (
                        UserStatus.ACTIVE.value
                        if instance.status == UserStatus.INACTIVE.value
                        else UserStatus.INACTIVE.value
                    )
                    data = {"status": new_status}

                    serializer = self.get_serializer(instance, data=data, partial=True)
                    if serializer.is_valid():
                        serializer.save()
                        UserToken.objects.filter(user=serializer.instance).delete()
                        return Response(
                            {
                                "details": f"Coordinator status has been successfully udated.",
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
