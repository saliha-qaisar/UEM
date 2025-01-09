from django.db import models
from users.models.user import BaseUser
from users.utils import History
from django.forms import ValidationError
from datetime import date


class Coordinator(BaseUser):
    """
    Coordinator Model extends the BaseUser model and includes any additional attributes or methods specific to a Coordinator.
    """

    designation = models.ForeignKey("Designation", on_delete=models.SET_NULL, null=True)
    designation_history = models.JSONField(
        default=History.default_history, null=True, blank=True
    )

    def __str__(self) -> str:
        """
        String representation of the client object.
        """

        return f"{self.first_name} {self.last_name} ({self.email})"
    
    def update_history(self, history, new_id):
        """
        Updates the history dictionary with the new_id as the new current history and the previous current history as the previous history.

        Args:
            history (dict): The history dictionary to be updated.
            new_id (int): The id of the new current history.

        Returns:
            dict: The updated history dictionary.
        """
        current_history = history.get("current")

        if current_history:
            current_history = History.get_object_from_dict(current_history)
            current_history.end_date = date.today()
            history["previous"].append(current_history.to_dict())

        history["current"] = History(
            id=new_id, start_date=date.today(), end_date=None
        ).to_dict()

        return history
    
    def clean(self) -> None:
        """
        Performs custom validations on the client's data.

        Raises:
            ValidationError: If any validation check fails, such as when the phone number is not present.
        """

        if not self.email:
            raise ValidationError("Email is required for coordinator.")
        
        if self.pk:
            previous_instance = Coordinator.objects.get(pk=self.pk)

            if previous_instance.designation != self.designation:
                self.designation_history = self.update_history(
                    self.designation_history,
                    self.designation.id if self.designation else None,
                )
        else:
            if self.designation:
                self.designation_history = self.update_history(
                    self.designation_history, self.designation.id
                )
 

    def save(self, *args, **kwargs) -> None:
        """
        Saves the Client instance after performing the clean method to ensure
        validation is passed.

        Args:
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.
        """

        self.clean()
        super(Coordinator, self).save(*args, **kwargs)
            
    
    class Meta:
        verbose_name = "Coordinator"
        verbose_name_plural = "Coordinators"
