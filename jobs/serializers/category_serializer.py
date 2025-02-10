from rest_framework.serializers import ModelSerializer
from users.serializers import SkillSerializer
from rest_framework import serializers
from jobs.serializers import (
    AttachmentSerializer,
    SegregationTypeSerializer,
    CategoryTypeSerializer,
)
from jobs.models import Category


class CategorySerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    attachments = AttachmentSerializer(many=True, required=False)
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "description",
            "segregation_type",
            "attachments",
            "category_type",
            "parent_category",
            "number_of_hours",
            "job_type",
            "discount",
            "no_of_employees",
            "is_active",
            "price_per_unit",
            "skills",
            "children",
        ]

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["segregation_type"] = SegregationTypeSerializer(
            instance.segregation_type
        ).data
        representation["skills"] = SkillSerializer(instance.skills, many=True).data
        return representation

    def get_children(self, obj):
        # Recursively get all children (subcategories)
        children = obj.children.all()
        serializer = CategorySerializer(children, many=True)
        return serializer.data
