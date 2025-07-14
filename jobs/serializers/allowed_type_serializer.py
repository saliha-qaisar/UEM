from rest_framework.serializers import ModelSerializer

from jobs.models import AllowedParentType


class AllowedParentTypeSerializer(ModelSerializer):

    class Meta:
        model = AllowedParentType
        fields = "__all__"
