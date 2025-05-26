from django.db import models
from users.models import Timestamp
from phonenumber_field.modelfields import PhoneNumberField


class ContactSupport(Timestamp):
    """
    Model representing a Contact Support.
    """

    phone_number = PhoneNumberField(
        max_length=250, unique=True, blank=False, null=False
    )
