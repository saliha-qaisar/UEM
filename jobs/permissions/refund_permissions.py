from rest_framework.permissions import BasePermission
from users.enums import UserTypes, UserStatus


class IsFinanceManager(BasePermission):
    """
    Custom permission to check if the user is a Finance Manager.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:

            return (
                request.user._get_user_type()
                in [
                    UserTypes.FINANCE_MANAGER.value,
                ]
                and request.user.status == UserStatus.ACTIVE
            )

        return False


class IsSuperAdmin(BasePermission):
    """
    Custom permission to check if the user is a Super Admin.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:

            return (
                request.user._get_user_type()
                in [
                    UserTypes.SUPER_ADMIN.value,
                ]
                and request.user.status == UserStatus.ACTIVE
            )

        return False
