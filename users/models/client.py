from django.core.exceptions import ValidationError

from users.models.managers import ClientManager
from users.models.user import BaseUser


class Client(BaseUser):
    """
    Model inherited from timestamp to represent a client's basic personal information.
    """

    objects = ClientManager()

    class Meta:
        verbose_name = "Client"
        verbose_name_plural = "Clients"

    def clean(self) -> None:
        """
        Performs custom validations on the client's data.

        Raises:
            ValidationError: If the email is not present.
        """
        if not self.email:
            raise ValidationError("Email is required for clients.")

        super().clean()

    def save(self, *args, **kwargs) -> None:
        """
        Saves the client instance to the database, first performing custom validation checks.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Raises:
            ValidationError: If any validation check fails, such as when the email is not present.
        """

        self.full_clean()

        super(Client, self).save(*args, **kwargs)
