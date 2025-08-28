from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from users.enums import UserStatus, UserTypes


class IsClientActive(BasePermission):
    """
    Custom permission to allow access only to client with an 'active' status.
    """

    def has_permission(self, request, view):
        phone_number = request.data.get("phone_number")
        if not phone_number:
            raise PermissionDenied("Phone number is required.")
        from users.models import Client

        try:
            client = Client.objects.get(phone_number=phone_number)
        except Client.DoesNotExist:
            raise PermissionDenied("No client found with this phone number.")

        if client.status == UserStatus.INACTIVE.value:
            raise PermissionDenied("Your account is inactive, Please contact Admin!")

        if client.status == UserStatus.OFF_BOARDED.value:
            raise PermissionDenied(
                "Your account has been Offboarded, Please contact Admin!"
            )

        return (
            client.status == UserStatus.ACTIVE.value
            or client.status == UserStatus.ON_BOARDED.value
        )


class CanUpdateInfoOfClient(BasePermission):
    def has_object_permission(self, request, view, obj):

        if obj.status == UserStatus.OFF_BOARDED.value:
            return request.user.is_superuser

        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.COORDINATOR,
        ]:
            return True

        if request.user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            return obj.id == request.user.id

        return False
