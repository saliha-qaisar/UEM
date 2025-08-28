from rest_framework.permissions import BasePermission

from users.enums import UserTypes, UserStatus


class CustomUserPermission(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_superuser:
            return True

        if view.action == "list":
            return (
                request.user.is_superuser
                or request.user._get_user_type() == UserTypes.COORDINATOR
            )

        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True

        return (
            request.user._get_user_type() == UserTypes.COORDINATOR
            or obj.id == request.user.id
        )


class CanUpdateInfoOfClient(BasePermission):
    def has_object_permission(self, request, view, obj):

        if obj.status == UserStatus.OFF_BOARDED.value:
            return request.user.is_superuser

        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.COORDINATOR,
        ]:
            return True

        if request.user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            return obj.id == request.user.id

        return False
