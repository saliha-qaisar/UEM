from django.db import models
from rest_framework.exceptions import ValidationError

from users.models import Timestamp
from jobs.models.location_entity_type import LocationEntityType
from jobs.models.region import Region


class LocationEntity(Timestamp):
    """
    Model to represent a Location Entity
    """

    name = models.CharField(max_length=250)
    description = models.TextField(null=True, blank=True)
    location_entity_type = models.ForeignKey(
        LocationEntityType, on_delete=models.CASCADE
    )
    region = models.ForeignKey(Region, on_delete=models.CASCADE)
    longitude = models.FloatField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )

    def clean(self):
        """
        Validate that the parent entity's type is allowed based on AllowedParentType.
        """
        if self.parent:
            if not self.location_entity_type:
                raise ValidationError("The entity must have an assigned type.")
            if not self.parent.location_entity_type:
                raise ValidationError("The parent entity must have an assigned type.")

            allowed_parent_types = self.location_entity_type.allowed_parent_types.all()
            if self.parent.location_entity_type not in allowed_parent_types:
                raise ValidationError(
                    f"The parent type '{self.parent.location_entity_type.name}' is not allowed "
                    f"for the entity type '{self.location_entity_type.name}'."
                )

        super().clean()

    def save(self, *args, **kwargs):
        """
        Override the save method to ensure validation before saving.
        """
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        """
        String representation of the Entity object.
        """

        return self.name + " (" + self.location_entity_type.name + ")"
