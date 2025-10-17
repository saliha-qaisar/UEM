from firebase_admin import messaging
from fcm_django.models import FCMDevice
from users.enums import UserStatus
import logging
logger = logging.getLogger(__name__)


def send_silent_notification_to_user(user, data_payload):
    """
    Send silent notification to all devices of a user
    
    Args:
        user: Target user
        data_payload: Dictionary with your data (no notification keys)
    """
    try:
        logger.info(f"Starting silent notification for user_id: {user.id}")
        logger.debug(f"Data payload: {data_payload}")
        
        if user.status != UserStatus.ACTIVE.value:
            logger.warning(f"User {user.id} is not active. Status: {user.status}")
            return {"success": False, "error": "User is not active"}
        
        logger.info(f"User {user.id} is active, fetching devices...")
        
        devices = FCMDevice.objects.filter(user=user.id)
        device_count = devices.count()
        
        if not devices.exists():
            logger.warning(f"No devices registered for user {user.id}")
            return {"success": False, "error": "No devices registered"}
        
        logger.info(f"Found {device_count} device(s) for user {user.id}")
        
        results = []
        successful_sends = 0
        
        for idx, device in enumerate(devices, 1):
            logger.debug(f"Processing device {idx}/{device_count} - ID: {device.id}")
            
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
                successful_sends += 1
                logger.info(
                    f" Successfully sent to device {device.id} for user {user.id}. "
                    f"Message ID: {response}"
                )
                results.append(
                    {"device_id": device.id, "success": True, "message_id": response}
                )
            except Exception as e:
                logger.error(
                    f" Failed to send to device {device.id} for user {user.id}. "
                    f"Error: {str(e)}",
                    exc_info=True
                )
                results.append(
                    {"device_id": device.id, "success": False, "error": str(e)}
                )
        
        # Final summary
        overall_success = any(r["success"] for r in results)
        logger.info(
            f"Silent notification completed for user {user.id}. "
            f"Success: {overall_success}, "
            f"Sent: {successful_sends}/{device_count}"
        )
        
        return {"success": overall_success, "results": results}
    
    except Exception as e:
        logger.error(
            f"Unexpected error in send_silent_notification_to_user for user {user.id}: {str(e)}",
            exc_info=True
        )
        return {"success": False, "error": str(e)}