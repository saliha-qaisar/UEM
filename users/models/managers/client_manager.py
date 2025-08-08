from django.db import models

from users.models.managers.user_manager import UserManager


class ClientManager(UserManager, models.Manager):
    def create_client(self, phone_number, **extra_fields):
        if not phone_number:
            raise ValueError("Phone number must be set for Client")

        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(None)
        user.save(using=self._db)
        return user

    def get_client_by_id(self, client_id):
        """
        Retrieve an client by ID.
        """
        return self.get(pk=client_id)

    def get_client_by_email_or_phone(self, email_or_phone):
        """
        Retrieve an client by Email or Phone Number.
        """
        return self.get(
            models.Q(email=email_or_phone) | models.Q(phone_number=email_or_phone),
        )
