from django.db import models
from inventories.models import ItemInstance
from inventories.enums import SOFT_DELETE_STATUS_CHOICES, SoftDeleteStatus
from users.models.timestamp import Timestamp


class SoftDeleteRequest(Timestamp):
    """
    Model to track soft delete requests for ItemInstance.
    """

    item_instance = models.ForeignKey(
        ItemInstance, on_delete=models.CASCADE, related_name='soft_delete_requests'
    )
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=SOFT_DELETE_STATUS_CHOICES,
        default=SoftDeleteStatus.PENDING,
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        """
        Saves the soft delete request and updates the item instance accordingly.

        If the status changed to APPROVED, it decreases the quantity of the item instance.
        """
        if self.pk:
            old_status = SoftDeleteRequest.objects.get(pk=self.pk).status
        else:
            old_status = None

        super().save(*args, **kwargs)

        if (
            self.status == SoftDeleteStatus.APPROVED
            and old_status != SoftDeleteStatus.APPROVED
        ):
            item = self.item_instance.item
            item.quantity -= 1
            item.save()
