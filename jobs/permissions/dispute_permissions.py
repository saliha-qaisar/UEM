from rest_framework.permissions import BasePermission

from users.enums import UserTypes


class IsCoordinator(BasePermission):
    """
    Custom permission to allow access only to authenticated coordinators.
    """

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user._get_user_type() == UserTypes.COORDINATOR.value
        )
