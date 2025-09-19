from strenum import StrEnum


class AllowedDesignations(StrEnum):
    SUPER_ADMIN = "Super Admin"
    FINANCE_MANAGER = "Finance Manager"
    INVENTORY_MANAGER = "Inventory Manager"
    HR = "HR"
    SUPERVISOR = "Supervisor"


ALLOWED_DESIGNATIONS = [(choice.name, choice.value) for choice in AllowedDesignations]
