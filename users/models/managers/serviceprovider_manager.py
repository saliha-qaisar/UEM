from django.db import models

from users.models.managers import UserManager


class ServiceProviderManager(UserManager, models.Manager):
    def create_serviceprovider(self, phone_number, **extra_fields):
        if not phone_number:
            raise ValueError("Phone number must be set for Service Provider")

        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(None)
        user.save(using=self._db)
        return user

    def get_service_provider_by_id(self, serviceprovider_id):
        """
        Retrieve an service provider by ID.
        """
        return self.get(pk=serviceprovider_id)
