from rest_framework import serializers

from users.models.user import BaseUser


class BaseUserSerializer(serializers.ModelSerializer):
    """
    Serializer for the base user model.
    """

    class Meta:
        model = BaseUser
        fields = ["id", "email", "first_name", "last_name", "phone_number", "gender"]
