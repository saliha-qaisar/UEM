from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from users.decorators.module_access_decorators import ModuleAccessPermission
from users.enums import UserStatus, UserTypes


class IsserviceProviderActive(BasePermission):
    """
    Custom permission to allow access only to employees with an 'active' status.
    """

    def has_permission(self, request, view):
        phone_number = request.data.get("phone_number")
        if not phone_number:
            raise PermissionDenied("Phone number is required.")
        from users.models import ServiceProvider

        try:
            service_provider = ServiceProvider.objects.get(phone_number=phone_number)
        except ServiceProvider.DoesNotExist:
            raise PermissionDenied("No Service provider found with this phone number.")

        if service_provider.status == UserStatus.INACTIVE.value:
            raise PermissionDenied("Your account is inactive, Please contact Admin!.")

        if service_provider.status == UserStatus.OFF_BOARDED.value:
            raise PermissionDenied(
                "Your account has been Offboarded, Please contact Admin!"
            )

        return (
            service_provider.status == UserStatus.ACTIVE.value
            or service_provider.status == UserStatus.ON_BOARDED.value
        )


class CanUpdateOrDeleteServiceprovider(BasePermission):
    def has_object_permission(self, request, view, obj):
        # Allow only super admins to update or delete employees
        if obj.status == UserStatus.OFF_BOARDED:
            if request.method in ["PUT", "PATCH", "DELETE"]:
                return request.user.is_superuser

        else:
            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.COORDINATOR,
            ]

        return False


class CanUpdateNumberOfServiceprovider(BasePermission):
    def has_object_permission(self, request, view, obj):
        if hasattr(request.user, "coordinator"):
            return ModuleAccessPermission().has_permission(request, view)

        if request.user._get_user_type() in [
            UserTypes.SERVICE_PROVIDER,
        ]:
            return obj.id == request.user.id

        return False


class CanCreateOrViewAllServiceprovider(BasePermission):
    def has_permission(self, request, view):
        if hasattr(request.user, "coordinator"):
            return ModuleAccessPermission().has_permission(request, view)
        if request.method in ["GET"]:
            if "pk" in view.kwargs:

                return request.user._get_user_type() in [
                    UserTypes.SERVICE_PROVIDER,
                ]

        return False

    def has_object_permission(self, request, view, obj):
        if hasattr(request.user, "coordinator"):
            return ModuleAccessPermission().has_permission(request, view)
        if request.method in ["GET"]:
            return obj.id == request.user.id
        return False
