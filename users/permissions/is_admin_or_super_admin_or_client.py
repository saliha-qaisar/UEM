from rest_framework.permissions import BasePermission
from users.decorators.module_access_decorators import ModuleAccessPermission
from users.enums import UserTypes, UserStatus


class IsAdminOrCoordinatorOrActiveClient(BasePermission):

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            user_type = request.user._get_user_type()

            if hasattr(request.user, "coordinator"):
                return ModuleAccessPermission().has_permission(request, view)

            return (
                user_type == UserTypes.CLIENT
                and request.user.status == UserStatus.ACTIVE
            )
        return False
