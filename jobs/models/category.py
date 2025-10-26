from django.db import models, IntegrityError
from django.db.models import Q
from django.forms import ValidationError

from jobs.models import CategoryType

from users.models.timestamp import Timestamp


class Category(Timestamp):
    """
    Model to represent  hierarchical Categories.
    """

    name = models.CharField(max_length=250)
    description = models.TextField(null=True, blank=True)
    category_type = models.ForeignKey(CategoryType, on_delete=models.CASCADE)

    parent_category = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )

    is_active = models.BooleanField(default=True)
    is_popular = models.BooleanField(default=False)

    def __str__(self):
        """
        String representation of the categories object.
        """

        return f"{self.name} - {self.category_type.name}"

    class Meta:
        verbose_name = "Categories"
        verbose_name_plural = " Categories"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["parent_category", "name"],
                name="unique_child_name_per_parent",
                condition=Q(parent_category__isnull=False),
            ),
            # Unique name at top-level (no parent)
            models.UniqueConstraint(
                fields=["name"],
                name="unique_top_level_category_name",
                condition=Q(parent_category__isnull=True),
            ),
        ]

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
                "A job category cannot have  parent of same hierarchical level."
            )

        if self.category_type in CategoryType.get_all_last_nodes():
            if self.parent_category is None:
                raise ValidationError("Parent Category is required.")

    def is_only_in_hierarchy(self, active=False):
        """
        Check if this category is the only one at its level:
        - If it has a parent, check if it's the only child of that parent.
        - If it has no parent, check if it's the only top-level category.
        """
        if self.parent_category and active:
            return (
                not Category.objects.filter(
                    parent_category=self.parent_category, is_active=active
                )
                .exclude(pk=self.pk)
                .exists()
            )
        elif self.parent_category:
            return (
                not Category.objects.filter(parent_category=self.parent_category)
                .exclude(pk=self.pk)
                .exists()
            )
        else:
            return (
                not Category.objects.filter(parent_category__isnull=True)
                .exclude(pk=self.pk)
                .exists()
            )

    def save(self, *args, **kwargs):
        try:
            self.full_clean()
            super().save(*args, **kwargs)
        except (ValidationError, IntegrityError) as e:
            message = str(e)

            if "unique_child_name_per_parent" in message:
                raise ValidationError(
                    {
                        "name": "This name already exists under the selected parent category."
                    }
                )
            elif "unique_top_level_category_name" in message:
                raise ValidationError(
                    {"name": "A top-level category with this name already exists."}
                )
            else:
                raise
