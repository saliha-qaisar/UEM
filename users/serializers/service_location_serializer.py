from rest_framework import serializers
from django.contrib.gis.geos import Point
from users.models import ServiceLocation


class ServiceLocationSerializer(serializers.ModelSerializer):

    location = serializers.SerializerMethodField()
    coordinates = serializers.ListField(
        child=serializers.FloatField(),
        write_only=True,
        help_text="GeoJSON coordinates in [longitude, latitude] format",
    )

    class Meta:
        model = ServiceLocation
        fields = [
            "id",
            "title",
            "city",
            "district",
            "radius_km",
            "street",
            "building_number",
            "postal_code",
            "location",
            "coordinates",
            "google_maps_url",
            "is_active",
        ]
        read_only_fields = ["id", "location"]

    def get_location(self, obj):
        """Return GeoJSON for location"""
        if obj.location:
            return {"type": "Point", "coordinates": [obj.location.x, obj.location.y]}
        return None

    def validate_coordinates(self, value):
        """
        Ensure coordinates are within Saudi Arabia.
        """
        if len(value) != 2:
            raise serializers.ValidationError(
                "Coordinates must be [longitude, latitude]."
            )

        lon, lat = value
        if not ServiceLocation.is_within_ksa(lat, lon):
            raise serializers.ValidationError(
                "Coordinates must be within Saudi Arabia boundaries."
            )
        return value

    def validate(self, attrs):
        city = attrs.get("city")
        district = attrs.get("district")
        coords = attrs.get("coordinates")

        if coords:
            point = Point(coords[0], coords[1], srid=4326)

            if ServiceLocation.objects.filter(
                city=city, district=district, location=point
            ).exists():
                raise serializers.ValidationError(
                    {"coordinates": "This city, district and location already exists."}
                )
        return attrs

    def create(self, validated_data):
        coords = validated_data.pop("coordinates", None)
        if coords:
            validated_data["location"] = Point(coords[0], coords[1], srid=4326)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        coords = validated_data.pop("coordinates", None)
        if coords:
            validated_data["location"] = Point(coords[0], coords[1], srid=4326)
        return super().update(instance, validated_data)


class ServiceLocationUpdateSerializer(serializers.ModelSerializer):
    location = serializers.SerializerMethodField(read_only=True)
    coordinates = serializers.ListField(
        child=serializers.FloatField(),
        write_only=True,
        required=False,  # optional for update
        help_text="GeoJSON coordinates in [longitude, latitude] format",
    )

    class Meta:
        model = ServiceLocation
        fields = [
            "id",
            "title",
            "city",
            "district",
            "radius_km",
            "street",
            "building_number",
            "postal_code",
            "location",
            "coordinates",
            "google_maps_url",
            "is_active",
        ]
        read_only_fields = ["id", "location"]

    def get_location(self, obj):
        """Return GeoJSON for location"""
        if obj.location:
            return {"type": "Point", "coordinates": [obj.location.x, obj.location.y]}
        return None

    def validate_coordinates(self, value):
        """Ensure coordinates are valid and inside KSA"""
        if len(value) != 2:
            raise serializers.ValidationError(
                "Coordinates must be [longitude, latitude]."
            )

        lon, lat = value
        if not ServiceLocation.is_within_ksa(lat, lon):
            raise serializers.ValidationError(
                "Coordinates must be within Saudi Arabia boundaries."
            )
        return value

    def validate(self, attrs):
        """Check uniqueness against other records, excluding self"""
        city = attrs.get("city", getattr(self.instance, "city", None))
        district = attrs.get("district", getattr(self.instance, "district", None))
        coords = attrs.get("coordinates")

        if coords:
            point = Point(coords[0], coords[1], srid=4326)

            qs = ServiceLocation.objects.filter(
                city=city, district=district, location=point
            ).exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"coordinates": "This city, district and location already exists."}
                )

        return attrs

    def update(self, instance, validated_data):
        coords = validated_data.pop("coordinates", None)
        if coords:
            validated_data["location"] = Point(coords[0], coords[1], srid=4326)
        return super().update(instance, validated_data)
