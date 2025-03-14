from rest_framework import serializers

from users.models import Vendor
from inventories.models import Inventory
from users.models.vendor_document import VendorDocument


class VendorDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorDocument
        fields = "__all__"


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
            "company_name",
            "vat_number",
            "crn",
            "iban",
            "address",
        ]


class VendorRegistrationSerializer(serializers.ModelSerializer):
    documents = serializers.ListField(
        child=serializers.FileField(), write_only=True, required=False
    )
    uploaded_documents = VendorDocumentSerializer(
        source="documents", many=True, read_only=True
    )
    id = serializers.ReadOnlyField()

    class Meta:
        model = Vendor
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "password",
            "profile_picture",
            "date_of_birth",
            "gender",
            "company_name",
            "vat_number",
            "crn",
            "iban",
            "documents",
            "address",
            "uploaded_documents",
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
        documents = validated_data.pop("documents", [])
        validated_data["username"] = validated_data["email"]

        vendor = Vendor.objects.create_user(**validated_data)

        Inventory.objects.create(vendor=vendor)

        for document in documents:
            VendorDocument.objects.create(vendor=vendor, document=document)

        return vendor
