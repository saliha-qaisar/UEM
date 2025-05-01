from django.contrib.contenttypes.models import ContentType
from rest_framework.serializers import ModelSerializer
from rest_framework import serializers
from jobs.models.segregation_type import SegregationType
from jobs.serializers import (CategoryTypeSerializer)
from jobs.models import Category, Media
from jobs.serializers.seggregationn_type_serializer import SegregationTypeSerializer


class CategorySerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    media = serializers.SerializerMethodField()
    segregation_types = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "description",
            "segregation_types",
            "media",
            "category_type",
            "parent_category",
            "is_active",
            "children",
        ]

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["category_type"] = CategoryTypeSerializer(
            instance.category_type
        ).data
        return representation

    def get_children(self, obj):
        """
        This function is related to  { children = serializers.SerializerMethodField() }
        It fetches all sub-categories associated to that category and append it in children field.
        children field doesn't exist on Model Level.

        """
        children = obj.children.all()
        serializer = CategorySerializer(children, many=True)
        return serializer.data

    def get_media(self, obj):
        from jobs.models.media import Media
        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a category and append it to that category in segregation_types field.
        attachments don't exist on Model Level.

        """
        content_type = ContentType.objects.get_for_model(Category)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return [
            {
                "oss_object_key": media.oss_object_key,
                "media_url": media.media.url if media.media else None,
                "metadata": media.metadata,
            }
            for media in media_qs
        ]

    def get_segregation_types(self, obj):
        """
        This function is related to  { segregation_types = serializers.SerializerMethodField()}
        It fetches all seggregations for a category and append it to that category in attachments field.
        segregation_types don't exist on Model Level.

        """
        segregation_types = SegregationType.objects.filter(category=obj)
        serializer = SegregationTypeSerializer(segregation_types, many=True)
        return serializer.data
