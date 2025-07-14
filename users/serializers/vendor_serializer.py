import ast

from rest_framework import serializers

from inventories.models import Inventory
from users.models import Vendor
from users.models.vendor_document import VendorDocument


class VendorDocumentSerializer(serializers.ModelSerializer):

    class Meta:
        model = VendorDocument
        fields = "__all__"


class VendorSerializer(serializers.ModelSerializer):
    documents = serializers.ListField(child=serializers.CharField(), write_only=True)
    uploaded_documents = VendorDocumentSerializer(
        source="documents", many=True, read_only=True
    )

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
            "documents",
            "uploaded_documents",
        ]

    def update(self, instance, validated_data):
        documents_data = validated_data.pop("documents", [])

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if documents_data is not None:
            instance.documents.all().delete()
            for document in documents_data:
                VendorDocument.objects.create(vendor=instance, document=document)

        return instance


class VendorRegistrationSerializer(serializers.ModelSerializer):
    documents = serializers.ListField(child=serializers.CharField(), write_only=True)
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

        vendor = Vendor.objects.create_vendor(**validated_data)

        Inventory.objects.create(vendor=vendor)

        for document in documents:
            VendorDocument.objects.create(vendor=vendor, document=document)

        return vendor
