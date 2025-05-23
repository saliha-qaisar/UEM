from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Notification


def create_notification(user, title, message, url=None, module=None):
    """
    Utility function to create a notification for a user.
    The signal in models.py will automatically push this to the user's WebSocket.

    Args:
        user: User object or user ID
        title: Notification title
        message: Notification message
        url: Optional URL to redirect to when clicked
        module: Optional module identifier

    Returns:
        The created Notification object
    """
    if not isinstance(user, int):
        user_id = user.id
    else:
        user_id = user

    notification = Notification.objects.create(
        recipient_id=user_id, title=title, message=message, url=url, module=module
    )

    return notification
