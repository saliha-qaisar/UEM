from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from users.enums import UserTypes, UserStatus
from jobs.enums import RefundStatus
from users.decorators.module_access_decorators import ModuleAccessPermission


class IsFinanceManager(BasePermission):
    """
    Custom permission to check if the user is a Finance Manager.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                permission = ModuleAccessPermission().has_permission(request, view)
                if (
                    permission
                    and request.user._get_user_type() == UserTypes.FINANCE_MANAGER.value
                ):
                    return True

        return False


class CanCreateOrRetrieveRefund(BasePermission):
    """
    Custom permission to check if a user can create or retrieve refund.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user._get_user_type() == UserTypes.CLIENT.value:
                return view.action in [
                    "retrieve",
                ]

            if hasattr(request.user, "coordinator"):
                permission = ModuleAccessPermission().has_permission(request, view)
                if (
                    permission
                    and request.user._get_user_type() != UserTypes.FINANCE_MANAGER.value
                ):
                    return True

        return False

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:
            if request.user._get_user_type() == UserTypes.CLIENT.value:
                return obj.job.client == request.user
        return True


class CanPayAndProcessRefund(BasePermission):
    """
    Custom permission to allow Finance Managers to retrieve and proess a refund
    only when its status is IN_PROGRESS or FAILED.
    """

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                permission = ModuleAccessPermission().has_permission(request, view)

                if (
                    permission
                    and request.user._get_user_type() == UserTypes.FINANCE_MANAGER.value
                ):
                    return obj.status in [
                        RefundStatus.IN_PROGRESS.value,
                        RefundStatus.FAILED.value,
                    ]

        return False


class CanUpdateRefundStatus(BasePermission):
    """
    Custom permission to check if a user can update refund status.
    """

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                permission = ModuleAccessPermission().has_permission(request, view)

                if (
                    permission
                    and request.user._get_user_type() != UserTypes.FINANCE_MANAGER.value
                ):
                    return obj.status not in [
                        RefundStatus.FAILED.value,
                        RefundStatus.PROCESSED.value,
                    ]

        return False
