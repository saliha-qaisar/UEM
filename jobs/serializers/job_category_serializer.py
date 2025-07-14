from rest_framework import serializers

from jobs.models import JobCategory
from jobs.serializers.job_sub_category_serializer import JobSubCategorySerializer


class JobCategorySerializer(serializers.ModelSerializer):
    """
    Serializer for the JobCategory model.
    """

    class Meta:
        model = JobCategory
        fields = ("id", "name", "child_categories")

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["child_categories"] = JobSubCategorySerializer(
            instance.child_categories.all(), many=True
        ).data
        return representation
