from rest_framework import serializers

from users.models import ContactSupport


class ContactSupportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactSupport
        fields = "__all__"
