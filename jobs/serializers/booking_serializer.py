from rest_framework.serializers import ModelSerializer

from jobs.models import Booking


class BookingSerializer(ModelSerializer):
    class Meta:
        model = Booking
        fields = [
            "id",
            "job",
            "scheduled_time",
            "start_time",
            "date",
            "end_time",
            "estimated_completed_hours",
        ]
