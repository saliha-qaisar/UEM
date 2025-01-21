from rest_framework.permissions import BasePermission


class IsLoggedIn(BasePermission):
    """
    Custom permission to check if the user is logged in based on the user.is_logged_in field.
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)
