from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from users.models import Coordinator
from users.enums import HistoryType
from users.serializers.history_serializer import HistorySerializer
from users.utils import History


class CoordinatorSerializer(serializers.ModelSerializer):
    current_designation = serializers.SerializerMethodField()
    previous_designations = serializers.SerializerMethodField()

    class Meta:
        model = Coordinator
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "profile_picture",
            "date_of_birth",
            "gender",
            "designation",
            "current_designation",
            "previous_designations",
        ]


    def get_current_designation(self, obj):
        """Returns the current designation history as a nested serialized field."""
        current_designation = obj.designation_history.get("current")
        if current_designation:
            return HistorySerializer(
                History.get_object_from_dict(current_designation),
                context={"data_type": HistoryType.DESIGNATION},
            ).data
        return None

    def get_previous_designations(self, obj):
        """Returns the previous designations as a nested serialized field."""
        previous_designation = obj.designation_history.get("previous", [])
        return HistorySerializer(
            [History.get_object_from_dict(item) for item in previous_designation],
            context={"data_type": HistoryType.DESIGNATION},
            many=True,
        ).data



class CoordinatorRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coordinator
        fields = [
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "password",
            "profile_picture",
            "date_of_birth",
            "gender",
            "designation"
        ]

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
