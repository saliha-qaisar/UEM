from rest_framework.permissions import BasePermission
from jobs.models.subscription import Subscription
from users.enums import UserTypes, UserStatus


class IsClientSubscription(BasePermission):
    """
    Permission class to allow access only to users with CLIENT user type and ACTIVE status.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            return (
                request.user._get_user_type() == UserTypes.CLIENT
                and request.user.status == UserStatus.ACTIVE
            )
        return False

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:

            if obj.client.id == request.user.id:
                return True
        return False


class IsSubscriptionOwner(BasePermission):
    """
    Allows access only to the client who owns the subscription.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            subscription_id = view.kwargs.get("pk")
            if not subscription_id:
                return False

            try:
                subscription = Subscription.objects.select_related("client").get(
                    id=subscription_id
                )
            except Subscription.DoesNotExist:
                return False

            user = request.user

            return (
                hasattr(user, "client") and subscription.client == user.client and user
            )

        return False
