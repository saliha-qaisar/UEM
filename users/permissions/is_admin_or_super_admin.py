from rest_framework.permissions import BasePermission
from users.decorators.module_access_decorators import ModuleAccessPermission
from users.enums import UserTypes


class IsAdminOrSuperAdmin(BasePermission):
    """
    Custom permission to check if the user is an admin or super admin.
    """

    def has_permission(self, request, view):
        if hasattr(request.user, "coordinator"):
            return ModuleAccessPermission().has_permission(request, view)

        return False
