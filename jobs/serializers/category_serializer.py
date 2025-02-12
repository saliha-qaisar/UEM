from rest_framework.serializers import ModelSerializer
from rest_framework import serializers
from jobs.models.attachment import Attachment
from jobs.models.segregation_type import SegregationType
from jobs.serializers import (
    AttachmentSerializer,
    CategoryTypeSerializer,
)
from jobs.models import Category
from jobs.serializers.seggregationn_type_serializer import SegregationTypeSerializer


class CategorySerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    attachments = (
        serializers.SerializerMethodField()
    )  # Change here to use a SerializerMethodField
    segregation_types = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "description",
            "segregation_types",
            "attachments",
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
        # Recursively get all children (subcategories)
        children = obj.children.all()
        serializer = CategorySerializer(children, many=True)
        return serializer.data

    def get_attachments(self, obj):
        # Assuming your Attachment model has a ForeignKey to Category
        attachments = Attachment.objects.filter(
            category=obj
        )  # Change to your foreign key field if needed
        serializer = AttachmentSerializer(attachments, many=True)
        return serializer.data

    def get_segregation_types(self, obj):
        # Assuming SegregationType has a ForeignKey to Category
        segregation_types = SegregationType.objects.filter(
            category=obj
        )  # Change to your foreign key field if needed
        serializer = SegregationTypeSerializer(segregation_types, many=True)
        return serializer.data
