from rest_framework.permissions import BasePermission
from users.enums import UserTypes, UserStatus


class IsClient(BasePermission):
    """
    Permission class to allow access only to users with CLIENT user type and ACTIVE status.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            return (
                request.user._get_user_type() == UserTypes.CLIENT
                and request.user.status == UserStatus.ACTIVE
            )
        return False
