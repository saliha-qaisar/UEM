from django.db import models
from users.models import Timestamp, BaseUser
from rest_framework.exceptions import ValidationError


class Address(Timestamp):
    """
    Model representing a Address.
    """

    apartment_number = models.CharField(max_length=50, blank=True, null=True)
    building_number = models.CharField(max_length=50, blank=True, null=True)
    house_number = models.CharField(max_length=50, blank=True, null=True)
    street_name = models.CharField(max_length=255)
    district = models.CharField(max_length=255)
    city = models.CharField(max_length=255)
    postal_code = models.CharField(max_length=20)
    additional_number = models.CharField(max_length=50, blank=True, null=True)
    country = models.CharField(max_length=255)
    latitude = models.FloatField()
    longitude = models.FloatField()
    active = models.BooleanField(default=True)
    user = models.ForeignKey(BaseUser, on_delete=models.CASCADE)

    def clean(self):
        """
        Performs custom validation checks on the Address fields.

        Raises:
            ValidationError: If the combination of address fields is invalid.
        """
        if self.house_number:
            if self.apartment_number or self.building_number:
                raise ValidationError(
                    "If there is a house number, there should not be an apartment number or building number."
                )

        if self.apartment_number:
            if not self.building_number:
                raise ValidationError(
                    "If there is an apartment number, there must be a building number."
                )
            if self.house_number:
                raise ValidationError(
                    "If there is an apartment number, there should not be a house number."
                )

        if self.building_number and self.house_number:
            raise ValidationError(
                "If there is a building number, there should not be a house number."
            )

        super().clean()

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
        return f"{self.street_name}, {self.city}, {self.country}"
