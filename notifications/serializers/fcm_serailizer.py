from fcm_django.models import FCMDevice
from rest_framework import serializers


class FCMDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = FCMDevice
        fields = "__all__"
