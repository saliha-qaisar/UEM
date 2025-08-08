from django.db import models
from phonenumber_field.modelfields import PhoneNumberField

from users.models.timestamp import Timestamp


class ContactSupport(Timestamp):
    """
    Model representing a Contact Support.
    """

    phone_number = PhoneNumberField(
        max_length=250, unique=True, blank=False, null=False
    )
