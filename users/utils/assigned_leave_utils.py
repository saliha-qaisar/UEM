from users.models.assigned_leave import AssignedLeave
from django.utils.timezone import now


def create_assigned_leaves(employees, leave_types):
    try:
        current_year = now().year

        for employee in employees:
            for leave_type in leave_types:
                assigned_leave = AssignedLeave.objects.create(
                    leave_type=leave_type, employee=employee, year=current_year
                )

    except Exception as e:
        raise Exception(str(e))


def remove_assigned_leaves(employees, leave_types):
    try:
        current_year = now().year

        for employee in employees:
            for leave_type in leave_types:
                assigned_leave = AssignedLeave.objects.filter(
                    leave_type=leave_type, employee=employee, year=current_year
                ).first()
                if assigned_leave:
                    assigned_leave.delete()

    except Exception as e:
        raise Exception(str(e))
