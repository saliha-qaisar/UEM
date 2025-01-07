from rest_framework import serializers
from users.models import Client


class ClientSerializer(serializers.ModelSerializer):
    """
    Serializer for the client model.
    """

    password = serializers.CharField(write_only=True)

    class Meta:
        """
        Meta class for the ClientSerializer.
        """

        model = Client
        fields = "__all__"

    def get_user_type(self, obj):
        """
        Returns the user type of the coordinator.
        """
        return obj._get_user_type()

    def create(self, validated_data):
        """
        Create a new client based on the validated data.

        Args:
            validated_data (dict): Validated data from the serializer.

        Returns:
            Client: The newly created client.
        """
        password = validated_data.pop("password")
        client = Client(**validated_data)
        client.set_password(password)
        client.save()

        return client
