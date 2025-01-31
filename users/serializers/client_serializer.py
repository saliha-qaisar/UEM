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
            "password",
        ] + CommonUserFieldsMixin.common_fields

    def validate(self, attrs):
        if not attrs.get("email"):
            raise serializers.ValidationError(
                {"email": "Email is required for clients."}
            )
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for clients."}
            )
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data["username"] = validated_data["email"]
        return Client.objects.create_user(**validated_data)


class ClientTokenObtainPairSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()

    def validate(self, attrs):
        email_or_phone = attrs.get("username")
        password = attrs.get("password")
        client = Client.objects.get_client_by_email_or_phone(email_or_phone)

        if client and client.check_password(password):
            access_token = authenticate_and_generate_token(client)
            return {"access_token": access_token} 

        raise serializers.ValidationError("Invalid credentials")
