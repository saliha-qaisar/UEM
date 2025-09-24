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

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                return ModuleAccessPermission().has_permission(request, view)
        return False

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                permission = ModuleAccessPermission().has_permission(request, view)

                if permission:
                    new_status = request.data.get("status")
                    if not new_status:
                        raise PermissionDenied("Status is required")

                    if request.user._get_user_type() == UserTypes.FINANCE_MANAGER.value:
                        if new_status in [
                            RefundStatus.PENDING.value,
                            RefundStatus.IN_PROGRESS.value,
                            RefundStatus.NOT_APPLICABLE.value,
                        ]:
                            raise PermissionDenied(
                                "You do not have the permission to change the refund status to pending, in progress, or not applicable."
                            )

                        if new_status == RefundStatus.PROCESSED.value:
                            raise PermissionDenied(
                                "You cannot change the refund status to processed without providing proofs."
                            )

                        if (
                            new_status == RefundStatus.FAILED.value
                            and obj.status
                            not in [
                                RefundStatus.IN_PROGRESS.value,
                            ]
                        ):
                            raise PermissionDenied(
                                "You cannot change the refund status to failed if its not in progress."
                            )

                        return True

                    else:
                        if obj.status in [
                            RefundStatus.PROCESSED.value,
                            RefundStatus.FAILED.value,
                        ]:
                            raise PermissionDenied(
                                "You do not have the permission to change the refund status if its being processed or failed."
                            )

                        if new_status in [
                            RefundStatus.PROCESSED.value,
                            RefundStatus.FAILED.value,
                        ]:
                            raise PermissionDenied(
                                "You do not have the permission to change the refund status to processed or failed."
                            )

                        return True

        return False
