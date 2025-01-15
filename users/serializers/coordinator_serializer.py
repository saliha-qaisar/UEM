from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from users.models import Coordinator


class CoordinatorSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = Coordinator
        fields = "__all__"


class CoordinatorRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coordinator
        fields = ["email", "phone_number", "password"]

    def validate(self, attrs):
        if not attrs.get("email"):
            raise serializers.ValidationError(
                {"email": "Email is required for coordinator."}
            )
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for coordinator."}
            )
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data["username"] = validated_data["email"]
        return Coordinator.objects.create_user(**validated_data)


class CoordinatorTokenObtainPairSerializer(TokenObtainPairSerializer):
    class Meta:
        model = Coordinator
        fields = ["username", "password"]

    def validate(self, attrs):
        email_or_phone = attrs.get("username")
        password = attrs.get("password")
        user = Coordinator.objects.get_coordinator_by_email_or_phone(email_or_phone)

        if user and user.check_password(password):
            data = super().validate({"username": user.email, "password": password})
            return data

        raise serializers.ValidationError("Invalid credentials")
