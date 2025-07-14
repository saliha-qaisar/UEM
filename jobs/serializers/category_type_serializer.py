from rest_framework.serializers import ModelSerializer

from jobs.models import CategoryType


class CategoryTypeSerializer(ModelSerializer):

    class Meta:
        model = CategoryType
        fields = "__all__"
