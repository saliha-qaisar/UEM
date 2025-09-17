from rest_framework.permissions import BasePermission
from rest_framework.exceptions import PermissionDenied
from users.enums import UserTypes


class IsAdminOrWorkerHimself(BasePermission):
    """
    Permission to allow:
    - Only Employee of That job, Super Coordinator can create Adds on Jobs.
    """

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if request.user.is_superuser or request.user._get_user_type() in [
                UserTypes.ADMIN,
                UserTypes.SUPER_ADMIN,
            ]:
                return True

            user = request.user

            job_id = request.data.get("job_id", None)

            if user._get_user_type() == UserTypes.EMPLOYEE:
                from jobs.models import JobEmployee
                from jobs.enums import EmployeeJobStatus

                job_employees = JobEmployee.objects.filter(
                    job__id=int(job_id),
                ).exclude(
                    status__in=[
                        EmployeeJobStatus.CANCELLED.value,
                        EmployeeJobStatus.EMPLOYEE_REJECTED.value,
                        EmployeeJobStatus.PENDING_REQUEST.value,
                    ]
                )
                if not job_employees.filter(employee=user).exists():
                    raise PermissionDenied(
                        "You don't have permission to perform this action."
                    )

                else:
                    return True

        return False
