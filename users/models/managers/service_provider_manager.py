from django.db import models


from users.models.managers.employee_manager import EmployeeManager


class ServiceProviderManager(EmployeeManager, models.Manager):
    def create_service_provider(self, phone_number, **extra_fields):
        return super().create_employee(phone_number=phone_number, **extra_fields)

    def get_service_provider_by_id(self, service_provider_id):
        """
        Retrieve an service provider by ID.
        """
        return self.get(pk=service_provider_id)
