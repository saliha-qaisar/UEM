from rest_framework.serializers import ModelSerializer

from jobs.models import Booking


# Serializer for Booking
class BookingSerializer(ModelSerializer):
    class Meta:
        model = Booking
        fields = ["id", "job", "start_time", "end_time", "date"]
