from users.enums.user_types import UserTypes


def get_employee_or_service_provider(employee_id):
    try:
        from users.models import Employee, ServiceProvider

        target_emp = None
        target_emp = Employee.objects.get(id=employee_id)
        if target_emp._get_user_type() == UserTypes.SERVICE_PROVIDER.value:
            target_emp = ServiceProvider.objects.get(id=employee_id)
        return target_emp
    except Exception as e:
        return Exception("Invalid employee or service provider ID.")
