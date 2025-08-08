from django.db import models
from rest_framework.exceptions import ValidationError

from users.models.user import BaseUser
from users.models.timestamp import Timestamp


class Address(Timestamp):
    """
    Model representing a Address.
    """

    address = models.CharField(max_length=250, null=True, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    active = models.BooleanField(default=True)
    user = models.ForeignKey(
        BaseUser, on_delete=models.CASCADE, related_name="addresses"
    )

    def save(self, *args, **kwargs):
        """
        Saves the Address instance to the database, first setting any active addresses to inactive
        for the same user, and then performing custom validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails.
        """
        if self.active:
            Address.objects.filter(user=self.user, active=True).update(active=False)

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        """
        Returns a string representation of the Address object.

        The string representation is a concatenation of the street name, city and country.
        """
        return f"{self.address}, {self.latitude}, {self.longitude} {self.user}"
