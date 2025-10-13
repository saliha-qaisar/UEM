from rest_framework.permissions import BasePermission
from users.enums import UserTypes


class AddressPermission(BasePermission):
    """
    Custom permission to allow only Coordinators and Super Admins to manage address.
    Employees can access their own addresses and add their addresses.
    Or Activate the address.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user._get_user_type() in [
                UserTypes.COORDINATOR,
                UserTypes.ADMIN,
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
                UserTypes.CLIENT,
            ]:
                return True

        return False


class IsUserAddress(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user._get_user_type() in [
                UserTypes.COORDINATOR,
                UserTypes.ADMIN,
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
                UserTypes.CLIENT,
            ]:
                return True

        return False

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:

            if request.user._get_user_type() in [
                UserTypes.CLIENT,
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
            ]:

                return obj.user.id == request.user.id

        return False
