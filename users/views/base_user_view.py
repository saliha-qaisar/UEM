import os
from datetime import datetime, timedelta, timezone

from django.core.cache import cache
from dotenv import load_dotenv
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.authentications import UserLoggedInAuthentication
from users.enums import UserTypes, DeliveryWorkerSkill
from users.models.user import BaseUser
from users.models.user_token import UserToken
from users.permissions.user_permission import get_user_permissions
from users.utils import get_user_from_token
from users.enums import UserResponse
from fcm_django.models import FCMDevice

load_dotenv()

TOKEN_TIMEOUT = int(os.getenv("TOKEN_TIMEOUT"))


class UserViewSet(viewsets.ViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["post"])
    def logout(self, request):
        user = request.user
        device_id = request.query_params.get("device_id", None)
        from django.utils import timezone

        tz = timezone.get_current_timezone()

        now = datetime.now(tz=tz)

        auth_header = request.headers.get("Authorization", "")
        token_value = auth_header.replace("Bearer ", "").replace("Token ", "")
        user_token = UserToken.objects.filter(
            user=user, token=token_value, is_active=True
        ).delete()

        has_active_tokens = UserToken.objects.filter(user=user, is_active=True).exists()

        if device_id:
            FCMDevice.objects.filter(user=user, device_id=device_id).delete()
        if not has_active_tokens:
            user.is_logged_in = False

            user.save(update_fields=["is_logged_in"])

        if hasattr(user, "phone_number"):
            cache.delete(f"otp_{user.phone_number}")
            cache.delete(f"resend_otp_{user.phone_number}")

        return Response(
            {"details": UserResponse.USER_205_USER_LOGGED_OUT},
            status=status.HTTP_205_RESET_CONTENT,
        )

    @action(detail=False, methods=["get"])
    def me(self, request):
        from users.serializers import AddressSerializer

        user = get_user_from_token(request)

        if not user:
            return Response(
                {"error": UserResponse.USER_404_NOT_FOUND},
                status=status.HTTP_404_NOT_FOUND,
            )
        user = BaseUser.objects.select_related("employee__serviceprovider").get(
            id=user.id
        )
        user_type = user._get_user_type()

        address_obj = user.addresses.filter(active=True).first()

        user_data = {
            "id": user.id,
            "email": user.email,
            "phone_number": str(user.phone_number),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "status": user.status,
            "user_type": user_type,
            "profile_picture": user.profile_picture if user.profile_picture else None,
            "address": AddressSerializer(address_obj).data if address_obj else None,
        }
        if request.user._is_coordinator():
            perm = get_user_permissions(request.user)
            user_data["modules"] = [p.value for p in perm]

        if user_type == UserTypes.EMPLOYEE or user_type == UserTypes.SERVICE_PROVIDER:
            from users.models import Employee

            user = Employee.objects.select_related("serviceprovider").get(id=user.id)
            user_data["is_delivery_supervisor"] = user.skills.filter(
                name=DeliveryWorkerSkill.DELIVERY_WORKER.value
            ).exists()
        return Response(user_data, status=status.HTTP_200_OK)
