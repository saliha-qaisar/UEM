from rest_framework import serializers


class ReorderItemSerializer(serializers.Serializer):
    subcategory_id = serializers.IntegerField()
    subcategory_name = serializers.CharField()
    booking_count = serializers.IntegerField()
    last_booked_at = serializers.DateTimeField(allow_null=True)


class ReorderSerializer(serializers.Serializer):
    message = serializers.CharField()
    data = ReorderItemSerializer(many=True)
    total_unique_subcategories = serializers.IntegerField()
    client_total_bookings = serializers.IntegerField()
