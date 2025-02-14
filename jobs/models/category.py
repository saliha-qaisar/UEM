from django.db import models
from django.forms import ValidationError

from jobs.models import CategoryType

from users.models.timestamp import Timestamp


class Category(Timestamp):
    """
    Model to represent  heirarchal Catgories.
    """

    name = models.CharField(max_length=250, unique=True)
    description = models.TextField(null=True, blank=True)
    category_type = models.ForeignKey(CategoryType, on_delete=models.CASCADE, null=True)

    parent_category = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )

    is_active = models.BooleanField(default=True)

    def __str__(self):
        """
        String representation of the categories object.
        """

        return f"{self.name} - {self.category_type.name}"

    class Meta:
        verbose_name = "Categories"
        verbose_name_plural = " Categories"

    def clean(self):
        super().clean()

        if self.parent_category and self.parent_category == self:
            raise ValidationError("A job category cannot be parent of itself")

        if (
            self.parent_category
            and self.parent_category.parent_category
            and self.parent_category.parent_category == self
        ):
            raise ValidationError(
                "A job category cannot be parent Category  of its parent."
            )
        if (
            self.parent_category
            and self.parent_category.category_type == self.category_type
        ):
            raise ValidationError(
                "A job category cannot have  parent of same herichical level."
            )

        if self.category_type in CategoryType.get_all_last_nodes():
            if self.parent_category is None:
                raise ValidationError("Parent Category is required.")

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
