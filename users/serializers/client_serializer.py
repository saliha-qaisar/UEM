from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from users.models import Client


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "profile_picture",
            "date_of_birth",
            "gender"
        ]



class ClientRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = [
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "password",
            "profile_picture",
            "date_of_birth",
            "gender"
        ]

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


class ClientTokenObtainPairSerializer(TokenObtainPairSerializer):
    class Meta:
        model = Client
        fields = ["username", "password"]

    def validate(self, attrs):
        email_or_phone = attrs.get("username")
        password = attrs.get("password")
        user = Client.objects.get_client_by_email_or_phone(email_or_phone)

        if user and user.check_password(password):
            data = super().validate({"username": user.email, "password": password})
            return data

        raise serializers.ValidationError("Invalid credentials")
