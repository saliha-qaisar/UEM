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
    SERVICE_PROVIDER = "serviceprovider"
    FINANCE_MANAGER = "Finance Manager"
    INVENTORY_MANAGER = "Inventory Manager"
    HR = "HR"
    SUPERVISOR = "Supervisor"
    SUPER_ADMIN = "Super Admin"
