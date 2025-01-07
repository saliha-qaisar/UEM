from rest_framework import serializers
from users.models import Coordinator


class CoordinatorSerializer(serializers.ModelSerializer):
    """
    Serializer for the coordinator model.
    """

    user_type = serializers.SerializerMethodField()

    class Meta:
        model = Coordinator
        fields = [
            "user_type",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "address",
        ]

    def get_user_type(self, obj):
        """
        Returns the user type of the coordinator.
        """
        return obj._get_user_type()
