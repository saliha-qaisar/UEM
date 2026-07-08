import os
import re
import time
from datetime import datetime, timedelta, timezone

import pyotp
from celery import shared_task
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from dotenv import load_dotenv
from rest_framework import status
from rest_framework.response import Response
from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client

from users.models.user_token import UserToken

from .jwt_utility import decode_token, encode_token
from fcm_django.models import FCMDevice

load_dotenv(override=True)

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")
OTP_TIMEOUT = os.getenv("OTP_TIMEOUT")
RESEND_OTP_TIMEOUT = os.getenv("RESEND_OTP_TIMEOUT")
EMPLOYEE_AUTH_URL = os.getenv("EMPLOYEE_AUTH_URL")
EMPLOYEE_AUTH_TOKEN_TIMEOUT = os.getenv("EMPLOYEE_AUTH_TOKEN_TIMEOUT")
EMPLOYEE_AUTH_URL_TIMEOUT = os.getenv("EMPLOYEE_AUTH_URL_TIMEOUT")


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


def generate_auth_link(user):
    payload = {
        "id": user.id,
        "phone_number": str(user.phone_number),
        "exp": datetime.now(tz=timezone.utc)
        + timedelta(hours=int(EMPLOYEE_AUTH_TOKEN_TIMEOUT)),
    }
    token = encode_token(payload)
    cache.set(
        f"auth_token_{user.id}",
        str(token),
        timeout=int(EMPLOYEE_AUTH_URL_TIMEOUT),
    )
    return f"{EMPLOYEE_AUTH_URL}?token={str(token)}"


@shared_task(
    bind=True, queue="default", routing_key="task.send_phone_otp", max_retries=3
)
def send_phone_otp(self, phone_number):
    """
    Background task to send OTP via Twilio with automatic retries in case of failure.

    - Generates a **new OTP** every time it resends the message.
    - Retries up to **3 times** if the SMS status is 'failed'.
    - Waits **1 minute (60 seconds) before retrying**.
    - Stops retrying if status is **'sent'** or **'delivered'**.

    Args:
        phone_number (str): The recipient's phone number.

    Returns:
        dict: {'message_sid': <SID>, 'status': <Final_Status>}
    """
    try:

        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        retry_count = 0
        retry_delay = 60

        while retry_count < 3:
            otp = generate_and_cached_otp(phone_number)
            message = client.messages.create(
                body=f"Your OTP is {otp}. It is valid for 5 minutes.",
                from_=TWILIO_NUMBER,
                to=str(phone_number),
            )
            message_sid = message.sid
            time.sleep(3)
            try:
                message_followup = client.messages(message_sid).fetch()
                message_status = message_followup.status

                if message_status in ["sent", "delivered"]:
                    return {"message_sid": message_sid, "status": message_status}

                if message_status == "failed":
                    retry_count += 1

                    if retry_count < 3:
                        time.sleep(retry_delay)
                    else:
                        return {"message_sid": message_sid, "status": "failed"}

            except TwilioRestException as e:
                print(f"Failed to fetch message status, retrying... Error: {e}")

        return {"message_sid": message_sid, "status": "failed"}

    except Exception as e:
        raise self.retry(exc=e, countdown=60)


def send_email_otp(email, otp):
    """
    Sends an OTP to the specified email address using an HTML email template.

    Args:
        email (str): The recipient's email address.
        otp (str): The one-time password to be sent.

    The email is rendered from a template, and the OTP is embedded within the message.
    """

    subject = "Your OTP Verification Code for Reset Password"
    message = render_to_string(
        "email/reset_password_otp.html",
        {
            "otp": otp,
        },
    )
    email = EmailMessage(subject, message, to=[email])
    email.content_subtype = "html"
    email.send()


def generate_and_cached_otp(phone_number):
    """
    Generates an OTP and caches it for the specified phone number for a specified timeout period.
    The OTP is generated using the pyotp library with a secret key of 'base32secret3232'.
    The OTP is then cached using Django's built-in cache framework with a key of 'otp_<phone_number>'.
    The default timeout period is 5 minutes, but this can be overridden by setting the OTP_TIMEOUT environment variable.
    Args:
        phone_number (str): The phone number to which the OTP should be sent.
    Returns:
        str: The generated OTP.
    """
    otp = pyotp.TOTP("base32secret3232").now()
    cache.set(f"otp_{phone_number}", otp, timeout=int(os.getenv("OTP_TIMEOUT", 300)))
    cache.set(
        f"resend_otp_{phone_number}",
        otp,
        timeout=int(os.getenv("RESEND_OTP_TIMEOUT", 30)),
    )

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
    email_pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"

    phone_pattern = r"^\+?[0-9]{8,15}$"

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
        "email/reset_password_link.html",
        {
            "reset_url": reset_url,
        },
    )
    email_message = EmailMessage(subject, message, to=[email])
    email_message.content_subtype = "html"
    email_message.send()


def reset_password_utility(token, new_password, confirm_password, model):
    """
    Utility function to reset a user's password.

    Args:
        token (str): The password reset token.
        new_password (str): The new password.
        confirm_password (str): The confirmation of the new password.

    Returns:
        Response: A response object with a JSON payload containing a success or error message.

    Raises:
        Response: If any validation fails or an error occurs.
    """
    if not token:
        return Response(
            {"error": "Token is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    cache_key = f"reset_token_{token}"

    cached_token = cache.get(cache_key)

    if not cached_token:
        return Response(
            {"error": "Invalid Token"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if new_password != confirm_password:
        return Response(
            {"error": "Passwords do not match."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        decoded_token = decode_token(token)

        if decoded_token["type"] != "password_reset":
            return Response(
                {"error": "Invalid token type."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_id = decoded_token["id"]
        user = model.objects.get(pk=user_id)

    except model.DoesNotExist:
        return Response(
            {"error": "User not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    except:
        return Response(
            {"error": "Invalid or expired reset link."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user.set_password(new_password)
    user.save()

    cache.delete(cache_key)

    return Response(
        {
            "details": "Password reset successfully. You can now log in with the new password."
        },
        status=status.HTTP_200_OK,
    )


def reset_password(user, new_password, confirm_password, model):
    try:
        if new_password != confirm_password:
            return Response(
                {"error": "Passwords do not match."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(new_password)
        user.save()
        send_password__email.delay(
            "Password Reset", user.email, new_password, "reset_password"
        )
        UserToken.objects.filter(user=user, is_active=True).delete()
        FCMDevice.objects.filter(user=user).delete()
        user.is_logged_in = False

        user.save(update_fields=["is_logged_in"])
        return Response(
            {
                "details": "Password reset successfully. You can now log in with the new password."
            },
            status=status.HTTP_200_OK,
        )
    except:
        return Response(
            {"error": "Invalid Password Reset."},
            status=status.HTTP_400_BAD_REQUEST,
        )


@shared_task(queue="nightly", routing_key="nightly.send_password__email")
def send_password__email(subject, email, password, html_page):
    """
    Sends a Profile Credential Email to the specified email address using an HTML email template.
    Args:
        email (str): The recipient's email address.
        Password (str): The URL to the password reset page.
    The email is rendered from a template, and the Password  is embedded within the message.
    """
    subject = subject
    message = render_to_string(
        f"email/{html_page}.html",
        {
            "email": email,
            "password": password,
        },
    )
    email_message = EmailMessage(subject, message, to=[email])
    email_message.content_subtype = "html"
    email_message.send()
