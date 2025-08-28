from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from users.enums import UserStatus, UserTypes


class IsEmployeeActive(BasePermission):
    """
    Custom permission to allow access only to employees with an 'active' status.
    """

    def has_permission(self, request, view):
        phone_number = request.data.get("phone_number")
        if not phone_number:
            raise PermissionDenied("Phone number is required.")
        from users.models import Employee

        try:
            employee = Employee.objects.get(phone_number=phone_number)
        except Employee.DoesNotExist:
            raise PermissionDenied("No employee found with this phone number.")

        if employee.status == UserStatus.INACTIVE.value:
            raise PermissionDenied("Your account is inactive, Please contact Admin!")

        if employee.status == UserStatus.OFF_BOARDED.value:
            raise PermissionDenied(
                "Your account has been Offboarded, Please contact Admin!"
            )

        return (
            employee.status == UserStatus.ACTIVE.value
            or employee.status == UserStatus.ON_BOARDED.value
        )


class CanViewOffboardedEmployee(BasePermission):
    def has_object_permission(self, request, view, obj):
        # Allow superusers and coordinators to view offboarded employees
        if obj.status == "offboarded":

            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.COORDINATOR,
            ]

        return False


class CanUpdateOrDeleteEmployee(BasePermission):
    def has_object_permission(self, request, view, obj):
        # Allow only super admins to update or delete employees
        if obj.status == UserStatus.OFF_BOARDED:
            if request.method in ["PUT", "PATCH", "DELETE"]:
                return request.user.is_superuser

        else:
            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.COORDINATOR,
            ]

        return False


class CanUpdateNumberOfEmployee(BasePermission):
    def has_object_permission(self, request, view, obj):

        if obj.status == UserStatus.OFF_BOARDED:
            return request.user.is_superuser

        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.COORDINATOR,
        ]:
            return True

        if request.user._get_user_type() in [
            UserTypes.EMPLOYEE,
        ]:
            return obj.id == request.user.id

        return False


class CanCreateOrViewAllEmployee(BasePermission):
    def has_permission(self, request, view):
        if request.method in ["GET"]:
            if "pk" in view.kwargs:

                return request.user.is_superuser or request.user._get_user_type() in [
                    UserTypes.COORDINATOR,
                    UserTypes.EMPLOYEE,
                ]
            else:
                return request.user.is_superuser or request.user._get_user_type() in [
                    UserTypes.COORDINATOR,
                ]

        if request.method == "POST":
            return request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.COORDINATOR,
            ]
        return False

    def has_object_permission(self, request, view, obj):
        if request.method in ["GET"]:
            return (
                request.user.is_superuser
                or request.user._get_user_type() in [UserTypes.COORDINATOR]
                or obj.id == request.user.id
            )
        return False
