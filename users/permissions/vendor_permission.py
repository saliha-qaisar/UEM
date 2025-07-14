from rest_framework.permissions import BasePermission

from users.enums import UserTypes


class VendorPermission(BasePermission):
    """
    Custom permission to allow only Coordinators and Super Admins to manage vendors.
    Vendors can access their own data but cannot manage other vendors.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user._get_user_type() in [
                UserTypes.COORDINATOR,
                UserTypes.ADMIN,
            ]:
                return True

            # TODO: uncomment these line in future when vendor have access to this app.
            # if request.user._get_user_type() == UserTypes.VENDOR:
            #     return view.action in ["retrieve", "update", "partial_update"]

        return False

    def has_object_permission(self, request, view, obj):
        if request.user._get_user_type() in [UserTypes.COORDINATOR, UserTypes.ADMIN]:
            return True

        return obj.id == request.user.id
