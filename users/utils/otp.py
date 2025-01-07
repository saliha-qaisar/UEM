import random
import os
from datetime import datetime
from twilio.rest import Client
from dotenv import load_dotenv

load_dotenv()


def generate_otp(length=6):
    """
    Generates a one-time password of a given length.

    Args:
        length (int): The length of the OTP to generate. Defaults to 6.

    Returns:
        str: The one-time password.
    """

    return ''.join(random.choices('0123456789', k=length))


def send_otp(phone_number, otp):
    """
    Sends an OTP to the specified phone number via Twilio.

    Args:
        phone_number (str): The recipient's phone number.
        otp (str): The one-time password to be sent.

    Returns:
        str: The SID of the sent message.

    Raises:
        ValueError: If there is an error sending the OTP.
    """

    try:
        account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        from_number = os.getenv("TWILIO_NUMBER")

        client = Client(account_sid, auth_token)
        message = client.messages.create(
            body=f"Your OTP is {otp}. It is valid for 5 minutes.",
            from_=from_number,
            to=str(phone_number),
        )
        return message.sid
    except Exception as e:
        raise ValueError(f"Failed to send OTP: {e}")


def validate_otp(user, otp):
    """
    Validates OTP for the given user.

    Args:
        user (BaseUser): The user object.
        otp (str): The OTP to be validated.

    Returns:
        bool: Whether the OTP is valid or not.
    """
    if not user.otp or not user.otp_expiry:
        return False

    if user.otp != otp:
        return False

    if datetime.now() > user.otp_expiry:
        return False

    return True
