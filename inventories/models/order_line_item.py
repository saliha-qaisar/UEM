from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import PurchaseOrder
from django.core.validators import MinValueValidator


class OrderLineItem(Timestamp):
    """
    Model representing a order line item.
    """

    batch = models.ForeignKey(
        "Batch", on_delete=models.CASCADE, related_name="line_items"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.SET_NULL, null=True, related_name="line_items"
    )
    line_total = models.FloatField(validators=[MinValueValidator(0.0)])

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):

        if self.batch:
            purchase_price = self.batch.purchase_price
            self.line_total = purchase_price * self.batch.quantity

        self.full_clean()
        super().save(*args, **kwargs)

        if self.purchase_order:
            self.purchase_order.update_total_amount()
