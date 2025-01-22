from rest_framework.permissions import BasePermission
from users.enums import UserTypes


class IsAdminOrSuperAdmin(BasePermission):
    """
    Custom permission to check if the user is an admin or super admin based on the user.is_staff field.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            import pdb

            pdb.set_trace()
            # Allow access if the user is staff (admin) or superuser
            return (
                request.user._get_user_type() == UserTypes.ADMIN
                or request.user._get_user_type() == UserTypes.COORDINATOR
            )

        return False
