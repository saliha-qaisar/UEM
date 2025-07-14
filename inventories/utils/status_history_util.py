from django.contrib.contenttypes.models import ContentType

from inventories.models.status_history import StatusHistory


def log_status_change(instance, new_status, user=None):
    StatusHistory.objects.create(
        content_type=ContentType.objects.get_for_model(instance),
        object_id=instance.pk,
        status=new_status,
        changed_by=user,
    )
