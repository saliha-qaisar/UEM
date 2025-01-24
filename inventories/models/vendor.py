from django.db import models
from users.models.timestamp import Timestamp
from phonenumber_field.modelfields import PhoneNumberField


class Vendor(Timestamp):
    """
    Model representing a vendor.
    """

    name = models.CharField(max_length=100)
    phone_number = PhoneNumberField(max_length=250, unique=True)
    email = models.EmailField(max_length=255, unique=True)
    address = models.CharField(max_length=200)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        """
        String representation of the Vendor object.
        """
        return f"{self.name} ({self.email} - {self.phone_number})"
