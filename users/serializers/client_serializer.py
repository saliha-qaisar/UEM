from rest_framework import serializers
from users.models import Client
from django.db import models
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class ClientSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = Client
        fields = "__all__"


class ClientRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = ["email", "phone_number", "password"]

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
        username_or_phone = attrs.get("username")
        password = attrs.get("password")
        user = Client.objects.get(
            models.Q(email=username_or_phone) | models.Q(phone_number=username_or_phone),
        )

        if user and user.check_password(password):
            data = super().validate({"username": user.email, "password": password})
            return data

        raise serializers.ValidationError("Invalid credentials")
