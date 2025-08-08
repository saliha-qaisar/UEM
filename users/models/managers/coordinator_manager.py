from django.db import models

from users.models.managers.user_manager import UserManager


class CoordinatorManager(UserManager, models.Manager):
    def get_coordinator_by_id(self, coordinator_id):
        """
        Retrieve an coordinator by ID.
        """
        return self.get(pk=coordinator_id)

    def get_coordinator_by_email_or_phone(self, email_or_phone):
        """
        Retrieve an coordinator by Email or Phone Number.
        """
        return self.get(
            models.Q(email=email_or_phone) | models.Q(phone_number=email_or_phone),
        )
