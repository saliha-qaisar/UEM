import os

from dotenv import load_dotenv
from rest_framework import serializers

from users.enums import HistoryType
from users.models import Coordinator
from users.serializers.address_serializer import AddressSerializer
from users.serializers.designation_serializer import DesignationSerializer
from users.serializers.history_serializer import HistorySerializer
from users.utils import CommonUserFieldsMixin, History, authenticate_and_generate_token

load_dotenv()

TOKEN_TIMEOUT = os.getenv("TOKEN_TIMEOUT")


class CoordinatorSerializer(serializers.ModelSerializer):
    # current_designation = serializers.SerializerMethodField()
    # previous_designations = serializers.SerializerMethodField()
    addresses = serializers.SerializerMethodField()

    class Meta:
        model = Coordinator
        fields = [
            "id",
            "designation",
            "addresses",
        ] + CommonUserFieldsMixin.common_fields

    def get_addresses(self, obj):
        return AddressSerializer(obj.addresses, many=True).data

    #### DO NOT REMOVE FOLLOWING FUNCTIONS ########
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

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        rep["designation"] = DesignationSerializer(instance.designation).data
        return rep


class CoordinatorRegistrationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Coordinator
        fields = [
            "id",
            "password",
            "designation",
        ] + CommonUserFieldsMixin.common_fields

        extra_kwargs = {
            "password": {"write_only": True},
        }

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
        validated_data["is_staff"] = True
        return Coordinator.objects.create_user(**validated_data)


class CoordinatorTokenObtainPairSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()

    def validate(self, attrs):
        email_or_phone = attrs.get("username")
        password = attrs.get("password")
        coordinator = Coordinator.objects.get_coordinator_by_email_or_phone(
            email_or_phone
        )

        if coordinator and coordinator.check_password(password):
            access_token = authenticate_and_generate_token(coordinator)
            return {"access_token": access_token}

        raise serializers.ValidationError("Invalid credentials")


class CoordinatorBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coordinator
        fields = ["id", "email", "first_name", "last_name"]
