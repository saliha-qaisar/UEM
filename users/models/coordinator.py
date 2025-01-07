from django.db import models
from users.models.user import BaseUser
from users.utils import History


class Coordinator(BaseUser):
    """
    Coordinator Model extends the BaseUser model and includes any additional attributes or methods specific to a Coordinator.
    """

    designation = models.ForeignKey('Designation', on_delete=models.SET_NULL, null=True)
    designation_history = models.JSONField(
        default=History.default_history, null=True, blank=True
    )

    def __str__(self) -> str:
        """
        String representation of the client object.
        """

        return f"{self.first_name} {self.last_name} ({self.email})"
