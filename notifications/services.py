from firebase_admin import messaging
from fcm_django.models import FCMDevice


def send_silent_notification_to_user(user, data_payload):
    """
    Send silent notification to all devices of a user

    Args:
        user: Target user
        data_payload: Dictionary with your data (no notification keys)
    """
    try:

        devices = FCMDevice.objects.filter(user=user.id)

        if not devices.exists():
            return {"success": False, "error": "No devices registered"}

        results = []
        for device in devices:
            # Construct the silent message
            message = messaging.Message(
                data=data_payload,  # Only data - no notification
                token=device.registration_id,
                android=messaging.AndroidConfig(
                    priority="high",
                    # Required for Android background handling
                    notification=messaging.AndroidNotification(
                        channel_id="high_importance_channel", sound="default"
                    ),
                ),
                apns=messaging.APNSConfig(
                    headers={"apns-priority": "10"},
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            content_available=True,  # Silent notification
                            sound="default",
                        )
                    ),
                ),
            )

            try:
                response = messaging.send(message)
                results.append(
                    {"device_id": device.id, "success": True, "message_id": response}
                )
            except Exception as e:
                results.append(
                    {"device_id": device.id, "success": False, "error": str(e)}
                )

        return {"success": any(r["success"] for r in results), "results": results}

    except Exception as e:
        return {"success": False, "error": str(e)}
