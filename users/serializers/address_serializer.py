from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator
from users.models import Address


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "id",
            "user",
            "latitude",
            "longitude",
            "active",
            "title",
            "address",
            "contract_client",
        ]

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        user = attrs.get("user", getattr(instance, "user", None))
        contract_client = attrs.get(
            "contract_client", getattr(instance, "contract_client", None)
        )

        latitude = attrs.get("latitude")
        longitude = attrs.get("longitude")

        if latitude and longitude:
            qs = Address.objects.filter(latitude=latitude, longitude=longitude)

            if user:
                qs = qs.filter(user=user)
            if contract_client:
                qs = qs.filter(contract_client=contract_client)

            if instance:
                qs = qs.exclude(pk=instance.pk)

            if qs.exists():
                raise serializers.ValidationError(
                    {"error": "This user already has a location at these coordinates."}
                )

        return attrs
