from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from users.enums import UserStatus, UserTypes


class CanRequestInventoryReturn(BasePermission):
    def has_permission(self, request, view):

        if request.user.is_superuser:
            if request.user._get_user_type() in [
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
            ]:

                return True

        return False

    def has_object_permission(self, request, view, obj):

        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.EMPLOYEE,
            UserTypes.SERVICE_PROVIDER,
        ]:
            employee_id = obj.item_assignment.inventory_request.employee.id
            if request.user.id == employee_id:
                return True

        return False
