from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from users.enums import UserStatus, UserTypes
from users.enums import UserResponse


class IsCoordinatorActive(BasePermission):
    """
    Custom permission to allow access only to employees with an 'active' status.
    """

    def has_permission(self, request, view):
        email_or_phone = request.data.get("username")
        if not email_or_phone:
            raise PermissionDenied("Username is required.")
        from users.models.coordinator import Coordinator

        try:
            coordinator = Coordinator.objects.get_coordinator_by_email_or_phone(
                email_or_phone
            )
        except Coordinator.DoesNotExist:
            raise PermissionDenied(UserResponse.USER_400_BAD_REQUEST)

        if coordinator.status == UserStatus.INACTIVE.value:
            raise PermissionDenied("Your account is inactive, Please contact Admin!.")

        if coordinator.status == UserStatus.OFF_BOARDED.value:
            raise PermissionDenied(
                "Your account has been Offboarded, Please contact Admin!"
            )

        return (
            coordinator.status == UserStatus.ACTIVE.value
            or coordinator.status == UserStatus.ON_BOARDED.value
        )


class CanViewOffboardedCoordinator(BasePermission):
    def has_object_permission(self, request, view, obj):
        # Allow superusers offboarded coordinator
        if obj.status == "offboarded":
            return request.user.is_superuser
        return False


class CanUpdateOrDeleteCoordinator(BasePermission):
    def has_object_permission(self, request, view, obj):
        if obj.status == UserStatus.OFF_BOARDED.value:
            if request.method in ["PUT", "PATCH", "DELETE"]:
                return request.user.is_superuser or request.user._get_user_type() in [
                    UserTypes.SUPER_ADMIN,
                ]

        else:
            return request.user.is_superuser or obj.id == request.user.id
        return False


class CanCreateOrViewAllCoordinator(BasePermission):
    def has_permission(self, request, view):
        if request.method in ["GET"]:
            if "pk" in view.kwargs:

                return request.user.is_superuser or request.user._get_user_type() in [
                    UserTypes.SUPER_ADMIN,
                ]
            else:
                return request.user.is_superuser or request.user._get_user_type() in [
                    UserTypes.SUPER_ADMIN
                ]

        if request.method == "POST":
            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.SUPER_ADMIN
            ]
        return False

    def has_object_permission(self, request, view, obj):
        if request.method in ["GET"]:
            return (
                request.user.is_superuser
                or request.user._get_user_type() in [UserTypes.SUPER_ADMIN]
                or obj.id == request.user.id
            )
        return False
