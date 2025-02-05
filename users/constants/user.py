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


class GeneralActions(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    PARTIAL_UPDATE = "partial_update"
    DESTROY = "destroy"
    List = "list"
    Retrieve = "retrieve"
    Login = "login"
