import os

from dotenv import load_dotenv
from rest_framework import serializers

from users.models import Client
from users.utils import CommonUserFieldsMixin, authenticate_and_generate_token

load_dotenv()

TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = [
            "id",
        ] + CommonUserFieldsMixin.common_fields


class ClientRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = [
            "id",
        ] + CommonUserFieldsMixin.common_fields

    def validate(self, attrs):
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for clients."}
            )
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data["username"] = validated_data["phone_number"]
        return Client.objects.create_client(**validated_data)
