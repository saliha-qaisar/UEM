import os
import re
import pyotp
from django.core.cache import cache
from dotenv import load_dotenv
from twilio.rest import Client
from django.core.mail import EmailMessage
from django.template.loader import render_to_string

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


def send_phone_otp(phone_number, otp):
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


def send_email_otp(email, otp):
    """
    Sends an OTP to the specified email address using an HTML email template.

    Args:
        email (str): The recipient's email address.
        otp (str): The one-time password to be sent.

    The email is rendered from a template, and the OTP is embedded within the message.
    """

    subject = 'Your OTP Verification Code for Reset Password'
    message = render_to_string(
        'email/reset_password_otp.html',
        {
            'otp': otp,
        },
    )
    email = EmailMessage(subject, message, to=[email])
    email.content_subtype = 'html'
    email.send()


def generate_and_cached_otp(phone_number):
    """
    Generates a one-time password (OTP) and caches it for a given phone number.

    Args:
        phone_number (str): The phone number for which the OTP is generated.

    Returns:
        str: The generated OTP.

    The OTP is cached with a key based on the phone number and has a timeout set by the OTP_TIMEOUT environment variable, defaulting to 90 seconds.
    """
    otp = pyotp.TOTP('base32secret3232').now()
    cache.set(f'otp_{phone_number}', otp, timeout=int(os.getenv("OTP_TIMEOUT", 300)))
    cached_otp = cache.get(f"otp_{phone_number}")
    return otp


def check_email_or_phone(email_or_phone):
    """
    Checks whether the given string is an email address or a phone number.

    Args:
        email_or_phone (str): The string to be checked.

    Returns:
        str: "email", "phone", or "unknown" depending on whether the string can be parsed as an email address or a phone number.

    The email address is validated using a regular expression that allows for a reasonable range of characters.
    The phone number is validated using a regular expression that allows for a phone number with an optional plus sign and a reasonable range of digits.
    """
    email_pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'

    phone_pattern = r'^\+?[0-9]{8,15}$'

    if re.match(email_pattern, email_or_phone):
        return "email"
    elif re.match(phone_pattern, email_or_phone):
        return "phone"
    else:
        return "unknown"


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
