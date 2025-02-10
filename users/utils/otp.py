import os

import pyotp
from django.core.cache import cache
from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")


def send_auth_link(phone_number, auth_link):
    try:
        account_sid = TWILIO_ACCOUNT_SID
        auth_token = TWILIO_AUTH_TOKEN
        from_number = TWILIO_NUMBER

        client = Client(account_sid, auth_token)
        message = client.messages.create(
            body=f"Please use this auth link for login {auth_link}",
            from_=from_number,
            to=str(phone_number),
        )
        return message.sid
    except Exception as e:
        raise ValueError(f"Failed to send OTP: {e}")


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
        account_sid = TWILIO_ACCOUNT_SID
        auth_token = TWILIO_AUTH_TOKEN
        from_number = TWILIO_NUMBER

        client = Client(account_sid, auth_token)
        message = client.messages.create(
            body=f"Your OTP is {otp}. It is valid for 90 seconds.",
            from_=from_number,
            to=str(phone_number),
        )
        return message.sid
    except Exception as e:
        raise ValueError(f"Failed to send OTP: {e}")


def generate_and_cached_otp(phone_number):
    otp = pyotp.TOTP('base32secret3232').now()
    cache.set(f'otp_{phone_number}', otp, timeout=int(os.getenv("OTP_TIMEOUT", 90)))
    return otp
