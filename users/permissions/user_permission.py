from rest_framework.permissions import BasePermission

from users.constants import PUBLIC_ACTIONS_USER


class CustomUserPermission(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_superuser:
            return True

        if view.action in PUBLIC_ACTIONS_USER:
            return True

        if view.action == "list":
            return request.user.is_superuser

        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True

        return request.user.is_staff or obj.id == request.user.id
