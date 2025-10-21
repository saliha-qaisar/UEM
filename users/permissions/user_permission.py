from rest_framework.permissions import BasePermission

from users.enums import UserTypes, UserStatus, AllowedDesignations


class CustomUserPermission(BasePermission):
    def has_permission(self, request, view):

        if request.user:
            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.ADMIN,
                UserTypes.SUPER_ADMIN,
                UserTypes.SUPERVISOR,
            ]

        return False

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.ADMIN,
            UserTypes.SUPER_ADMIN,
            UserTypes.SUPERVISOR,
        ]:
            return True

        if request.user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            return obj.id == request.user.id

        return False


class CanUpdateInfoOfClient(BasePermission):
    def has_object_permission(self, request, view, obj):

        if obj.status == UserStatus.OFF_BOARDED.value:
            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.ADMIN,
                UserTypes.SUPER_ADMIN,
                UserTypes.SUPERVISOR,
            ]

        if request.user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            return obj.id == request.user.id

        return False


from enum import Enum


class Modules(Enum):
    WORKER = "Employee"
    COORDINATOR = "Coordinator"
    DESIGNATION = "Designation"
    CONTACT_SUPPORT = "Contact Support"
    PUBLIC_HOLIDAYS = "Public Holidays"
    SKILL = "Skill"
    CATEGORY = "Category"
    ALL = "All"
    LEAVES = "Leaves"
    INVENTORY = "Inventory"
    REFUND = "Refund"
    PAYMENT = "Payment"
    DISPUTE = "Dispute"
    CLIENT = "Client"
    CONTRACT_CLIENT = "Contract Client"
    PAYROLL = "Payroll"
    JOB = "Job"
    LOCATION = "Location"
    SUBSCRIPTION = "Subscription"
    PERFORMANCE = "Performance"
    ANANLYTICAL_DASHBOARD = "Analytical Dashboard"


DESIGNATION_PERMISSIONS = {
    AllowedDesignations.SUPER_ADMIN: [
        Modules.COORDINATOR,
        Modules.WORKER,
        Modules.LEAVES,
        Modules.INVENTORY,
        Modules.REFUND,
        Modules.PAYMENT,
        Modules.DISPUTE,
        Modules.CLIENT,
        Modules.CONTRACT_CLIENT,
        Modules.JOB,
        Modules.DESIGNATION,
        Modules.PUBLIC_HOLIDAYS,
        Modules.SKILL,
        Modules.CATEGORY,
        Modules.LOCATION,
        Modules.CONTACT_SUPPORT,
        Modules.SUBSCRIPTION,
        Modules.PAYROLL,
        Modules.PERFORMANCE,
        Modules.ANANLYTICAL_DASHBOARD,
    ],
    AllowedDesignations.FINANCE_MANAGER: [
        Modules.PAYMENT,
        Modules.REFUND,
        Modules.PAYROLL,
        Modules.ANANLYTICAL_DASHBOARD,
    ],
    AllowedDesignations.INVENTORY_MANAGER: [Modules.INVENTORY],
    AllowedDesignations.HR: [
        Modules.WORKER,
        Modules.LEAVES,
        Modules.PUBLIC_HOLIDAYS,
        Modules.PERFORMANCE,
    ],
    AllowedDesignations.SUPERVISOR: [
        Modules.LEAVES,
        Modules.JOB,
        Modules.DISPUTE,
        Modules.PUBLIC_HOLIDAYS,
        Modules.SKILL,
        Modules.CATEGORY,
        Modules.CLIENT,
        Modules.WORKER,
        Modules.LOCATION,
        Modules.CONTRACT_CLIENT,
        Modules.SUBSCRIPTION,
        Modules.PAYROLL,
        Modules.PERFORMANCE,
        Modules.ANANLYTICAL_DASHBOARD,
    ],
}


def get_user_permissions(user):
    """Helper function to get allowed modules for a user"""
    if not hasattr(user, "coordinator"):
        return []

    coordinator = user.coordinator
    designation_enum = AllowedDesignations(coordinator.designation.name)
    return DESIGNATION_PERMISSIONS.get(designation_enum, [])


def has_module_access(user, modules):
    """Check if user has access to a module"""
    # allowed_modules = get_user_permissions(user)
    # return module in allowed_modules or Modules.ALL in allowed_modules
    allowed_modules = set(get_user_permissions(user))

    # Normalize input
    if not isinstance(modules, (list, tuple, set)):
        modules = [modules]

    # All-powerful
    if Modules.ALL in allowed_modules:
        return True

    # At least one match
    return any(module in allowed_modules for module in modules)
