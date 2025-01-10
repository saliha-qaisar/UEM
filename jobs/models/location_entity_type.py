from django.db import models
from users.models import Timestamp
from rest_framework.exceptions import ValidationError


class LocationEntityType(Timestamp):
    """
    Model to represent Types of Location Entity.
    """

    name = models.CharField(max_length=250, unique=True)
    allowed_parent_types = models.ManyToManyField(
        "self",
        symmetrical=False,
        blank=True,
        related_name="allowed_parents",
        through="AllowedParentType",
    )

    def __str__(self):
        """
        String representation of the Location Entity Type object.
        """
        return self.name


class AllowedParentType(models.Model):
    """
    Model to represent Allowed Parent Types.
    """

    parent_entity_type = models.ForeignKey(
        LocationEntityType,
        on_delete=models.CASCADE,
        related_name="allowed_types_as_parent",
    )
    child_entity_type = models.ForeignKey(
        LocationEntityType,
        on_delete=models.CASCADE,
        related_name="allowed_types_as_child",
    )

    def is_circular(self):
        """
        Check for circular relationships by traversing the parent-child hierarchy.
        """
        parent = self.parent_entity_type
        child = self.child_entity_type

        while parent:
            if parent == child:
                return True

            if not parent.pk:
                return False

            parent_relation = AllowedParentType.objects.filter(
                child_entity_type=parent
            ).first()
            parent = parent_relation.parent_entity_type if parent_relation else None

        return False

    def clean(self):
        """
        Validate that the parent_entity_type is not the same as the child_entity_type.
        """
        if self.parent_entity_type == self.child_entity_type:
            raise ValidationError("A entity cannot be its parent itself.")

        if self.is_circular():
            raise ValidationError(
                "Circular relationship detected: An entity cannot indirectly reference itself as a parent."
            )

        super().clean()

    def save(self, *args, **kwargs):
        """
        Override the save method to ensure that feedback is only saved if valid.
        """
        self.full_clean()

        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                name="%(app_label)s_%(class)s_unique_relationships",
                fields=["parent_entity_type", "child_entity_type"],
            ),
        ]
