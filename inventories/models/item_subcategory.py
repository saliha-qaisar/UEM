from django.db import models
from users.models.timestamp import Timestamp
from inventories.models.item_category import ItemCategory


class ItemSubcategory(Timestamp):
    """
    Model representing a item Subcategory.
    """

    name = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)
    category = models.ForeignKey(
        ItemCategory, on_delete=models.CASCADE, related_name="subcategories"
    )

    def __str__(self):
        return f"{self.name} - {self.category.name}"

    class Meta:
        verbose_name = "Item Subcategory"
        verbose_name_plural = "Item Subcategories"
        ordering = ["-created_at"]
