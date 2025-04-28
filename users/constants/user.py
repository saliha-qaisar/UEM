from enum import StrEnum


EMPLOYEE_PUBLIC_ACTIONS = [
    "otp_verify",
    "authenticate_link",
]

CLIENT_PUBLIC_ACTIONS = [
    "create",
    "login",
    "forget_password_request",
    "forget_password_otp_verify",
    "reset_password",
]

COORDINATOR_PUBLIC_ACTIONS = [
    "forgot_password_link",
    "reset_password",
]
SKILL_PRIVATE_ACTIONS = ["create", "update", "partial_update", "destroy"]

LEAVES_TYPE_PRIVATE_ACTIONS = ["create", "update", "partial_update"]

PUBLIC_HOLIDAYS_PRIVATE_ACTIONS = ["create", "update", "partial_update"]


def get_time_table():

    return {
        "monday": [],
        "tuesday": [],
        "wednesday": [],
        "thursday": [],
        "friday": [],
        "saturday": [],
        "sunday": [],
    }
