from firebase_admin import messaging
from fcm_django.models import FCMDevice
from users.enums import UserStatus


def send_silent_notification_to_user(user, data_payload):
    """
    Send silent notification to all devices of a user

    Args:
        user: Target user
        data_payload: Dictionary with your data (no notification keys)
    """
    try:
        if user.status != UserStatus.ACTIVE.value:
            return {"success": False, "error": "User is not active"}

        devices = FCMDevice.objects.filter(user=user.id)

        if not devices.exists():
            print("No devices registered")
            return {"success": False, "error": "No devices registered"}

        results = []
        for device in devices:
            # Construct the silent message
            message = messaging.Message(
                data=data_payload,
                token=device.registration_id,
                android=messaging.AndroidConfig(
                    priority="high",
                    direct_boot_ok=True,
                ),
                apns=messaging.APNSConfig(
                    headers={"apns-priority": "10"},
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(content_available=True)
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
        print(results)

        return {"success": any(r["success"] for r in results), "results": results}

    except Exception as e:
        return {"success": False, "error": str(e)}
