from rest_framework.serializers import ModelSerializer
from jobs.models import SegregationType


class SegregationTypeSerializer(ModelSerializer):

    class Meta:
        model = SegregationType
        fields = "__all__"
