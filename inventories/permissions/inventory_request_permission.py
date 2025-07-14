from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from users.enums import UserStatus, UserTypes


class CanCreateInventoryRequest(BasePermission):
    def has_permission(self, request, view):

        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.EMPLOYEE,
            UserTypes.SERVICE_PROVIDER,
        ]:
            from jobs.models import Job

            job = request.data.get("job")
            if job:
                job = Job.objects.get(id=int(job))
                if request.user.id in job.employees.values_list("id", flat=True):
                    return True

        return False


class CanViewPendingInventoryRequest(BasePermission):
    def has_permission(self, request, view):
        if request.user.is_superuser or request.user._get_user_type() in [
            UserTypes.COORDINATOR,
        ]:
            return True

        return False
