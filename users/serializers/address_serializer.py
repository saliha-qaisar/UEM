from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator
from users.models import Address


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ["id", "user", "latitude", "longitude", "active", "title", "address"]

    def validate(self, attrs):
        user = attrs.get("user")
        latitude = attrs.get("latitude")
        longitude = attrs.get("longitude")

        if Address.objects.filter(
            user=user, latitude=latitude, longitude=longitude
        ).exists():
            raise serializers.ValidationError(
                {"error": "This user already has a location at these coordinates."}
            )
        return attrs
