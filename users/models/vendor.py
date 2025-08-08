from django.core.exceptions import ValidationError
from django.db import models

from users.models.user import BaseUser
from users.models.managers import VendorManager


class Vendor(BaseUser):
    """
    Model representing a vendor.
    """

    company_name = models.CharField(max_length=255, unique=True)
    vat_number = models.CharField(max_length=50)
    crn = models.CharField(max_length=50, unique=True)
    iban = models.CharField(max_length=50)
    address = models.CharField(max_length=255)

    objects = VendorManager()

    class Meta:
        verbose_name = "Vendor"
        verbose_name_plural = "Vendors"

    def clean(self) -> None:
        """qui
        Performs custom validations on the vendor's data.

        Raises:
            ValidationError: If the email is not present.
        """
        if not self.email:
            raise ValidationError("Email is required for vendors.")

        super().clean()

    def save(self, *args, **kwargs) -> None:
        """
        Saves the vendor instance to the database, first performing custom validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails, such as when the email is not present.
        """

        self.full_clean()

        super(Vendor, self).save(*args, **kwargs)
