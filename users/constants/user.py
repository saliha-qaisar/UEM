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


EMPLOYEE_REQUIRED_KEYS = {
    "employee_code",
    "nationality",
    "joining_date",
    "iqama_number",
    "iqama_issue_date",
    "iqama_expiry_date",
    "emergency_phone_number",
    "passport_number",
    "passport_issue_date",
    "passport_expiry_date",
}
EMPLOYEE_OPTIONAL_KEYS = {
    "designation",
    "profile_picture",
    "iqama_urls",
    "passport_urls",
    "status",
}
SERVICE_PROVIDER_REQUIRED_KEYS = {
    "company_name",
    "company_registration_number",
    "vat_number",
    "iban_number",
    "workload_limit",
    "address",
}
SERVICE_PROVIDER_OPTIONAL_KEYS = {"media_urls", "status"}


CONTRACT_REQUIRED_KEYS = [
    "first_name",
    "last_name",
    "contact_number",
    "start_date",
    "end_date",
    "service_days",
    "payment_term",
    "payment_start_date",
    "services",
]

CONTRACT_OPTIONAL_KEYS = [
    "email",
    "company_name",
    "vat",
    "crn",
    "resident_id",
    "pin_code",
    "contract_proposal",
    "service_proposal",
]

CONTRACT_SERVICE_KEYS = [
    "segregation_type",
    "start_date",
    "end_date",
    "no_of_hours",
    "no_of_employees",
    "price",
]

CONTRACT_SERVICE_DAYS = {
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
}
