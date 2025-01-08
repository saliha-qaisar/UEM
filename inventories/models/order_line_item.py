from django.db import models
from users.models.timestamp import Timestamp
from inventories.models import PurchaseOrder


class OrderLineItem(Timestamp):
    """
    Model representing a order line item.
    """

    # TODO: orderline item item id
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.SET_NULL, null=True, related_name='line_items'
    )
    quantity = models.IntegerField()
    line_total = models.FloatField()

    class Meta:
        ordering = ["-created_at"]
