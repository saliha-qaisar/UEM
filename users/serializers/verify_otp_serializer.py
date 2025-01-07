from rest_framework import serializers
from users.models import BaseUser
from django.core.exceptions import ObjectDoesNotExist


class VerifyOTPSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=15, required=True)
    otp = serializers.CharField(max_length=6, required=True)
    user = None

    def validate(self, data):
        phone_number = data.get('phone_number')
        try:
            self.user = BaseUser.objects.get(phone_number=phone_number)
        except ObjectDoesNotExist:
            raise serializers.ValidationError(
                {"phone_number": "User with this phone number does not exist."}
            )

        return data
