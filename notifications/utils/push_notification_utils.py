from users.enums import UserStatus
from notifications.models import Notification
from .silent_notification_utils import send_silent_notification_to_user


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
