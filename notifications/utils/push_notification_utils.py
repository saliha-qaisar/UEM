from users.enums import UserStatus
from notifications.models import Notification
from .silent_notification_utils import send_silent_notification_to_user


def push_notification_to_coordinators(title, message, type, url=None):
    """
    Push a notification to all active coordinators.

    Args:
        title: Notification title
        message: Notification body
        type: (Optional) Notification type
        url: (Optional) URL to be opened on click
    Returns:
        dict with success count and failure list
    """
    success_count = 0
    failures = []

    try:
        from users.models import Coordinator

        coordinators = Coordinator.objects.filter(status=UserStatus.ACTIVE.value)
        notifications = [
            Notification(
                recipient=coordinator,
                title=title,
                message=message,
                type=type,
            )
            for coordinator in coordinators
        ]

        Notification.objects.bulk_create(notifications)

        for coordinator in coordinators:
            try:
                payload = {
                    "type": "notification_update",
                    "user_id": str(coordinator.id),
                }
                send_silent_notification_to_user(coordinator, payload)
                success_count += 1
            except Exception as e:
                failures.append({"user_id": coordinator.id, "error": str(e)})

        return {
            "success": True,
            "notified_count": success_count,
            "failed": failures,
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


def push_notification_to_user(user, title, message, type=None, url=None):
    """
    Push notification to all devices of a user

    Args:
        user: Target user
        title: Notification title
        message: Notification message
        type: Notification type
        url: Notification url (where it should be opened)
    """
    try:
        if user.status != UserStatus.ACTIVE.value:
            return {"success": False, "error": "User is not active"}
        Notification.objects.create(
            recipient=user, title=title, message=message, type=type, url=url
        )
        payload = {
            "type": "notification_update",
            "user_id": str(user.id),
        }
        return send_silent_notification_to_user(user, payload)

    except Exception as e:
        return {"success": False, "error": str(e)}
