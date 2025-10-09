from django.db import models
from users.enums.user_types import UserTypes
from users.models import Timestamp, BaseUser
from rest_framework.exceptions import ValidationError


class Address(Timestamp):
    """
    Model representing a Address.
    """

    title = models.CharField(max_length=250, null=True, blank=True)

    address = models.CharField(max_length=250, null=True, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    active = models.BooleanField(default=True)
    user = models.ForeignKey(
        BaseUser,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="addresses",
    )

    contract_client = models.ForeignKey(
        "users.ContractClient",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="addresses",
    )

    class Meta:
        verbose_name = "Address"
        verbose_name_plural = "Addresses"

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
            qs = Address.objects.filter(active=True)

            if self.user:
                qs = qs.filter(user=self.user)
            elif self.contract_client:
                qs = qs.filter(contract_client=self.contract_client)

            qs.exclude(id=self.id).update(active=False)

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        """
        Returns a string representation of the Address object.

        The string representation is a concatenation of the street name, city and country.
        """

        owner = self.user or self.contract_client
        return f"{self.address}, {self.latitude}, {self.longitude} {owner}"

    def clean(self):

        if bool(self.user) == bool(self.contract_client):
            raise ValidationError(
                "Each address must be associated with exactly one entity — either a user or a contract client."
            )

        if self.user is not None and self.user._get_user_type() == UserTypes.CLIENT:
            if self.title is None:
                raise ValidationError("Title is required to save the address.")
