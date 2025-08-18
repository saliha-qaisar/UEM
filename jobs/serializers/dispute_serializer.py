from rest_framework import serializers
from jobs.models import Dispute
from jobs.serializers import JobBasicSerializer


class DisputeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dispute
        fields = '__all__'
        read_only_fields = ['resolved_at', 'created_at', 'updated_at']

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['job'] = JobBasicSerializer(instance.job).data
        return representation
