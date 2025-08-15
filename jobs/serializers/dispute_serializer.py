from rest_framework import serializers
from jobs.models import Dispute


class DisputeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dispute
        exclude = ['updated_at']
        read_only_fields = ['resolved_at', 'created_at']
