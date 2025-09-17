from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from jobs.enums.employee_job_status import EmployeeJobStatus
from jobs.models.job import JobEmployee
from users.decorators.module_access_decorators import ModuleAccessPermission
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
                if JobEmployee.objects.filter(
                    job=job,
                    employee=request.user,
                    status=EmployeeJobStatus.IN_PROGRESS.value,
                ).exists():
                    return True

        return False


class CanViewPendingInventoryRequest(BasePermission):
    def has_permission(self, request, view):
        if hasattr(request.user, "coordinator"):
            return ModuleAccessPermission().has_permission(request, view)

        return False
