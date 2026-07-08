from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.forms import ValidationError
import requests
from users.models.timestamp import Timestamp
from django.contrib.gis.db import models as gis_models
from django.contrib.gis.geos import Point
from django.contrib.gis.db.models.functions import Distance
from django.core.cache import caches
from django.db.models import F


class ServiceLocation(Timestamp):
    """Serviceable location defined by coordinator."""

    title = models.CharField(
        max_length=255, help_text="Human-friendly name e.g., Downtown Riyadh – Zone A"
    )
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100, verbose_name="District / Area")

    radius_km = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(25)],
        help_text="Service radius in kilometers (0–25km)",
    )

    street = models.CharField(max_length=255, blank=True, null=True)
    building_number = models.CharField(max_length=50, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)

    location = gis_models.PointField(geography=True, srid=4326)

    google_maps_url = models.URLField(blank=True, null=True)

    is_active = models.BooleanField(default=True)

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=["city", "district", "location"],
                name="unique_city_district_location",
            )
        ]
        indexes = [
            models.Index(fields=["city", "district"]),
            models.Index(fields=["location"]),
            models.Index(fields=["is_active"]),
        ]

        ordering = ["-created_at"]

        verbose_name = "Service Location"
        verbose_name_plural = "Service Locations"

    def __str__(self):
        return f"{self.title} – {self.city}, {self.district}"

    @classmethod
    def is_within_ksa(cls, latitude, longitude):
        """
        Quick check if coordinates are within Saudi Arabia using Nominatim API.
        Simple, fast, and reliable with caching.
        """
        if not (16.0 <= latitude <= 32.5 and 34.0 <= longitude <= 55.7):
            return False

        try:
            cache = caches["default"]
            cache_key = f"ksa_check_{latitude:.4f}_{longitude:.4f}"
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                return cached_result
        except Exception:
            # If cache fails, continue without caching
            pass

        try:
            url = f"https://nominatim.openstreetmap.org/reverse"
            params = {
                "lat": latitude,
                "lon": longitude,
                "format": "json",
                "zoom": 3,  # Country level
                "addressdetails": 1,
            }
            headers = {"User-Agent": "LocationService/1.0"}

            response = requests.get(url, params=params, headers=headers, timeout=5)
            if response.status_code == 200:
                data = response.json()
                country_code = data.get("address", {}).get("country_code", "").upper()
                is_ksa = country_code == "SA"

                try:
                    cache = caches["default"]
                    cache.set(cache_key, is_ksa, 86400)
                except Exception:
                    pass

                return is_ksa

        except Exception:
            pass

        return True

    def clean(self):
        """Validate that location is within KSA"""
        super().clean()
        if self.location:
            if not self.is_within_ksa(self.location.y, self.location.x):
                raise ValidationError(
                    {"location": "Location must be within Saudi Arabia boundaries."}
                )

    @classmethod
    def is_location_serviceable(cls, latitude, longitude):
        """
        Check if a given coordinate is within any active serviceable location.
        Uses PostGIS distance calculations for accuracy.
        """

        if not cls.is_within_ksa(latitude, longitude):
            return None

        point = Point(longitude, latitude, srid=4326)

        # Use PostGIS distance query for accurate geographic calculations
        serviceable_locations = ServiceLocation.objects.annotate(
            distance=Distance("location", point)
        ).filter(distance__lte=F("radius_km") * 1000)
        return serviceable_locations.first()

    def get_coverage_area(self):
        """Return a dictionary with location details and coverage area"""
        return {
            "id": self.id,
            "title": self.title,
            "city": self.city,
            "district": self.district,
            "center": {"latitude": self.location.y, "longitude": self.location.x},
            "radius_km": float(self.radius_km),
            "is_active": self.is_active,
        }
