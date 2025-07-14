from django.contrib.contenttypes.models import ContentType

from jobs.models import Media


def upload_media(object, media_urls, media_type, user):

    content_type = ContentType.objects.get_for_model(object)
    media_instances = [
        Media(
            content_type=content_type,
            object_id=object.id,
            oss_object_key=url,
            upload_by=user,
            metadata={},
            media_type=media_type,
        )
        for url in media_urls
    ]

    Media.objects.bulk_create(media_instances)
    return media_instances
