from django.db import models

from users.models.managers.user_manager import UserManager


class EmployeeManager(UserManager, models.Manager):
    def create_employee(self, phone_number, **extra_fields):
        if not phone_number:
            raise ValueError("Phone number must be set for Employee/Service Provider")

        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(None)
        user.save(using=self._db)
        return user

    def get_employee_by_id(self, employee_id):
        """
        Retrieve an employee by ID.
        """
        return self.get(pk=employee_id)

    def get_employee_by_phone_number(self, phone_number):
        """
        Retrieve an employee by phone number.
        """
        return self.get(phone_number=phone_number)
