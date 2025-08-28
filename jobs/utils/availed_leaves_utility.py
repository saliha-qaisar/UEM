from celery import shared_task

from django.utils.timezone import now

from users.enums.leaves_types_status import LeavesTypesStatus
from users.enums.user_status import UserStatus


@shared_task(queue="default", routing_key="task.create_yearly_leaves_quota")
def create_yearly_leaves_quota():
    from users.models import AssignedLeave, Employee, LeaveType

    current_year = now().year + 1
    for employee in Employee.objects.filter(status=UserStatus.ACTIVE.value).all():
        for leave_type in LeaveType.objects.filter(
            status=LeavesTypesStatus.ACTIVE.value
        ):
            AssignedLeave.objects.get_or_create(
                employee=employee,
                leave_type=leave_type,
                year=current_year,
                defaults={"utilized_count": 0},
            )
