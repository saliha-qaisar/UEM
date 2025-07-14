from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

from inventories.utils.status_history_util import log_status_change


class StatusHistoryMixin(models.Model):
    status = models.CharField(max_length=20)
    from inventories.models.status_history import StatusHistory

    status_history = GenericRelation(StatusHistory)

    class Meta:
        abstract = True

    def save_with_user(self, user=None, *args, **kwargs):
        is_new = self.pk is None

        if not is_new:
            previous = self.__class__.objects.get(pk=self.pk)
            if previous.status != self.status:
                super().full_clean()
                super().save(*args, **kwargs)
                log_status_change(self, self.status, user=user)
            else:
                super().full_clean()
                super().save(*args, **kwargs)
        else:
            super().full_clean()
            super().save(*args, **kwargs)
            log_status_change(self, self.status, user=user)
