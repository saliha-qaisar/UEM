from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from users.enums.user_types import UserTypes


class IsAdminOrWorkerHimself(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if (
                request.user.is_superuser
                or request.user._get_user_type() == UserTypes.EMPLOYEE
            ):
                return True
        return False
