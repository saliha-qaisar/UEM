from rest_framework.permissions import BasePermission

from users.constants import OWNER_ACTIONS


class CustomUserPermission(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_superuser:
            return True

        if view.action in OWNER_ACTIONS:
            return True

        if view.action == "list":
            return request.user.is_superuser

        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True

        return request.user.is_staff or obj.id == request.user.id
