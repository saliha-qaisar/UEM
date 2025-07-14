from fcm_django.models import FCMDevice
from firebase_admin import messaging

from users.enums import UserStatus


def push_real_time_notification_to_user(user, title, body, type, data_id):
    """
    Send real time  notification to all devices of a user

    Args:
        user: Target user
        title: Notification title
        message: Notification message
    """
    try:

        if user.status != UserStatus.ACTIVE.value:
            return {"success": False, "error": "User is not active"}

        devices = FCMDevice.objects.filter(user=user.id)

        if not devices.exists():
            print("No devices registered in real time notification")
            return {"success": False, "error": "No devices registered"}

        results = []
        for device in devices:
            print("here is the title and message", title, body)

            firebase_message = messaging.Message(
                token=device.registration_id,
                data={
                    "type": type,
                    "data_id": str(data_id),
                },
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        channel_id="default_channel", sound="default"
                    ),
                ),
                apns=messaging.APNSConfig(
                    headers={"apns-priority": "10"},
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            alert=messaging.ApsAlert(title=title, body=body),
                            content_available=True,
                            sound="default",
                        )
                    ),
                ),
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
            )

            try:
                response = messaging.send(firebase_message)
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
