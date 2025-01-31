import os

import pyotp
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")
OTP_TIMEOUT = os.getenv("OTP_TIMEOUT")
RESEND_OTP_TIMEOUT = os.getenv("RESEND_OTP_TIMEOUT")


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
    cache.set(f'otp_{phone_number}', otp, timeout=int(os.getenv("OTP_TIMEOUT", 300)))
    cache.set(f'resend_otp_{phone_number}', otp, timeout=int(os.getenv("RESEND_OTP_TIMEOUT", 30)))
    return otp


def send_password_reset_email(email, reset_url):
    """
    Sends a password reset link to the specified email address using an HTML email template.
    Args:
        email (str): The recipient's email address.
        reset_url (str): The URL to the password reset page.
    The email is rendered from a template, and the reset URL is embedded within the message.
    """
    subject = "Password Reset Request"
    message = render_to_string(
        'email/reset_password_link.html',
        {
            'reset_url': reset_url,
        },
    )
    email_message = EmailMessage(subject, message, to=[email])
    email_message.content_subtype = 'html'
    email_message.send()
