from rest_framework import serializers

from users.models import Holiday


class PublicHolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = "__all__"

    def create(self, validated_data):
        calendar_data = validated_data.pop("calendar", [])

        holiday = super().create(validated_data)
        if calendar_data:
            holiday.calendar.set(calendar_data)

        holiday.save()
        return holiday
