import os

from django.conf import settings
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from users.authentications import UserLoggedInAuthentication
from users.constants import PUBLIC_ACTIONS_COORDINATOR
from users.models import BaseUser, Coordinator
from users.permissions import CustomUserPermission
from users.serializers import (CoordinatorRegistrationSerializer,
                               CoordinatorSerializer,
                               CoordinatorTokenObtainPairSerializer)
from users.utils import send_password_reset_email

load_dotenv()

RESET_PASSWORD_LINK_EXPIRY = int(os.getenv('RESET_PASSWORD_LINK_EXPIRY'))


class CoordinatorViewSet(viewsets.ModelViewSet):
    queryset = Coordinator.objects.all()
    serializer_class = CoordinatorSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]


    def get_permissions(self):
        if self.action in PUBLIC_ACTIONS_COORDINATOR:
            return []
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            serializer = CoordinatorRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(
                    {"details": "Coordinator account has been successfully created."},
                    status=status.HTTP_201_CREATED,
                )
            return Response(
                {"error": "Validation failed.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": "An unexpected error occurred while creating the coordinator account.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=['post'], url_path='login', url_name='login')
    def login(self, request, *args, **kwargs):
        try:
            serializer = CoordinatorTokenObtainPairSerializer(data=request.data)
            if serializer.is_valid(raise_exception=True):
                return Response(
                    {"details": "Login successful.", "data": serializer.validated_data},
                    status=status.HTTP_200_OK
                )
            return Response(
                {"error": "Invalid credentials. Please check your email and password."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": "An error occurred during login.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=['post'], url_path='forgot-password-link')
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
                {"error": "No account found with this email."},
                status=status.HTTP_404_NOT_FOUND,
            )

        reset_token = RefreshToken.for_user(coordinator)
        reset_token["type"] = "password_reset"

        token_str = str(reset_token.access_token)

        reset_url = f"{settings.FRONTEND_URL}/reset-password/{token_str}/"

        send_password_reset_email(email, reset_url)

        return Response(
            {
                "details": "Password reset link sent successfully. Please check your email."
            },
            status=status.HTTP_200_OK,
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

        if not token:
            return Response(
                {"error": "Token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_password = request.data.get("new_password")
        confirm_password = request.data.get("confirm_password")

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

        except Coordinator.DoesNotExist:
            return Response(
                {"error": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        user.set_password(new_password)
        user.save()

        return Response(
            {
                "details": "Password reset successfully. You can now log in with the new password."
            },
            status=status.HTTP_200_OK,
        )
