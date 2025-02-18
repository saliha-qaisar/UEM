from enum import StrEnum


class UserTypes(StrEnum):
    """
    Enum for user types.
    """

    ADMIN = "admin"
    EMPLOYEE = "employee"
    COORDINATOR = "coordinator"
    CLIENT = "client"
    UNKNOWN = "unknown"
    SERVICE_PROVIDER = "ServiceProvider"
