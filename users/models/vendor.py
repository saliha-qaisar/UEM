from django.core.exceptions import ValidationError

from users.models import BaseUser


class Vendor(BaseUser):
    """
    Model representing a vendor.
    """

    class Meta:
        verbose_name = "Vendor"
        verbose_name_plural = "Vendors"

    def clean(self) -> None:
        """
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
