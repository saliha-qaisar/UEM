from django.db import models

from users.models.managers import UserManager


class ClientManager(UserManager, models.Manager):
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
