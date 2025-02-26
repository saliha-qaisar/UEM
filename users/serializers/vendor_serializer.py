from rest_framework import serializers

from users.models import Vendor
from inventories.models import Inventory


class VendorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vendor
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "profile_picture",
            "date_of_birth",
            "gender",
        ]


class VendorRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vendor
        fields = [
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "password",
            "profile_picture",
            "date_of_birth",
            "gender",
        ]

    def validate(self, attrs):
        if not attrs.get("email"):
            raise serializers.ValidationError(
                {"email": "Email is required for vendor."}
            )
        if not attrs.get("phone_number"):
            raise serializers.ValidationError(
                {"phone_number": "Phone number is required for vendor."}
            )
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data["username"] = validated_data["email"]

        vendor = Vendor.objects.create_user(**validated_data)

        Inventory.objects.create(vendor=vendor)

        return vendor
