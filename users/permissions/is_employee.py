from rest_framework.permissions import BasePermission
from users.enums import UserTypes, UserStatus


class IsEmployee(BasePermission):
    """
    Custom permission to check if the user is an Employee or Service Provider
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:

            return (
                request.user._get_user_type()
                in [UserTypes.SERVICE_PROVIDER.value, UserTypes.EMPLOYEE.value]
                and request.user.status == UserStatus.ACTIVE
            )

        return False
