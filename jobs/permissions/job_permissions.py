from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from users.enums import UserTypes


class IsAdminOrCoordinatorOrClientItself(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if (
                request.user.is_superuser
                or request.user._get_user_type() == UserTypes.COORDINATOR
            ):
                return True

            user = request.user

            client_id = request.data.get("client")
            prev_job = request.data.get("prev_jobs", None)
            from jobs.models import Job

            if prev_job:
                job = Job.objects.get(id=int(prev_job))
                if user.id in job.employees.values_list("id", flat=True):
                    return True
            if user._get_user_type() == UserTypes.CLIENT:
                if not client_id:
                    raise PermissionDenied("Client ID is required to create the job.")

                return str(user.id) == client_id

        return False


class CanViewOrFilterClientJobs(BasePermission):
    """
    Permission to allow:
    - Clients can only view their own jobs.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if (
                request.user.is_superuser
                or request.user._get_user_type() == UserTypes.COORDINATOR
            ):
                return True

            user = request.user

            client_id = request.query_params.get("client_id")
            if user._get_user_type() == UserTypes.CLIENT:
                if not client_id:
                    raise PermissionDenied("Client ID is required to access jobs.")

                return str(user.id) == client_id

        return False

    def has_object_permission(self, request, view, obj):
        if (
            request.user.is_superuser
            or request.user._get_user_type() == UserTypes.COORDINATOR
        ):
            return True

        if str(obj.client.id) == request.query_params.get("client_id"):
            return True

        return False


class CanViewEmployeeJobs(BasePermission):
    """
    Permission to allow:
    - Employees can only view their own jobs.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if (
                request.user.is_superuser
                or request.user._get_user_type() == UserTypes.COORDINATOR
            ):
                return True

            user = request.user

            employee_id = request.query_params.get("employee_id")

            if (
                user._get_user_type() == UserTypes.EMPLOYEE
                or user._get_user_type() == UserTypes.SERVICE_PROVIDER
            ):
                if not employee_id:
                    raise PermissionDenied("Employee ID is required to access jobs.")

                return str(user.id) == employee_id

        return False

    def has_object_permission(self, request, view, obj):
        if (
            request.user.is_superuser
            or request.user._get_user_type() == UserTypes.COORDINATOR
        ):
            return True

        job_employees = obj.employees.all()

        for job_employee in job_employees:
            if job_employee.id == int(request.query_params.get("employee_id")):
                return True

        return False


class CanUpdateJobStatus(BasePermission):
    """
    Permission to allow:
    - Employees can only Update Status of their  own jobs.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.COORDINATOR,
                UserTypes.EMPLOYEE,
                UserTypes.SERVICE_PROVIDER,
                UserTypes.CLIENT,
            ]:
                return True

        return False

    def has_object_permission(self, request, view, obj):
        if obj.employees.filter(id=request.user.id).exists():
            return True

        if (
            request.user.is_superuser
            or request.user._get_user_type() == UserTypes.COORDINATOR
        ):
            return True
        if obj.client_id == request.user.id and request.data["status"] == "Cancelled":
            return True

        raise PermissionDenied("You do not have permission to perform this action.")


class CanUpdateFeedback(BasePermission):
    """
    Permission to allow:
    - Employees can only Update Status of their  own jobs.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.CLIENT,
            ]:
                return True

        return False

    def has_object_permission(self, request, view, obj):
        if obj.client_id == request.user.id:
            return True

        if request.user.is_superuser:
            return True

        raise PermissionDenied("You do not have permission to perform this action.")
