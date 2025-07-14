from rest_framework import serializers

from users.models.designation import Designation


class DesignationSerializer(serializers.ModelSerializer):
    """
    Serializer for the Designation model.
    """

    class Meta:
        model = Designation
        fields = "__all__"
