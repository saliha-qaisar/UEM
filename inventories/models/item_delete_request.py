from django.db import models
from inventories.models import ItemInstance
from inventories.enums import REQUEST_CHOICES, RequestStatus
from users.models.timestamp import Timestamp


class ItemDeleteRequest(Timestamp):
    """
    Model to track delete requests for ItemInstance.
    """

    item_instance = models.ForeignKey(
        ItemInstance, on_delete=models.CASCADE, related_name='delete_requests'
    )
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=REQUEST_CHOICES,
        default=RequestStatus.PENDING,
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        """
        Saves the soft delete request and updates the item instance accordingly.

        If the status changed to APPROVED, it decreases the quantity of the item instance.
        """
        if self.pk:
            old_status = ItemDeleteRequest.objects.get(pk=self.pk).status
        else:
            old_status = None

        super().save(*args, **kwargs)

        if (
            self.status == RequestStatus.APPROVED
            and old_status != RequestStatus.APPROVED
        ):
            item = self.item_instance.item
            item.quantity -= 1
            item.save()
