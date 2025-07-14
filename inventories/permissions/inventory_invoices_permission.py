from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from users.enums import UserStatus, UserTypes


class CanPayOrRejectInventoryInvoice(BasePermission):
    def has_permission(self, request, view):

        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            return True

        return False

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            client_id = obj.inventory_request.job.client.id
            if request.user.id == client_id:
                return True

        return False
