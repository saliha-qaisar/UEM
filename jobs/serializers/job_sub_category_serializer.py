from rest_framework import serializers

from jobs.models import JobSubcategory


class JobSubCategorySerializer(serializers.ModelSerializer):
    """
    Serializer for the JobCategory model.
    """

    class Meta:
        model = JobSubcategory
        exclude = ["parent_categories"]
