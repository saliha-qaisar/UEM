from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied

from users.decorators.module_access_decorators import ModuleAccessPermission
from users.enums.user_types import UserTypes


class IsAdminOrWorkerHimself(BasePermission):
    def has_permission(self, request, view):

        if hasattr(request.user, "coordinator"):
            return ModuleAccessPermission().has_permission(request, view)

        if request.user._get_user_type() in [
            UserTypes.EMPLOYEE,
            UserTypes.SERVICE_PROVIDER,
        ]:
            return True
        return False
