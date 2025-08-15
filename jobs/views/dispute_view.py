from rest_framework import viewsets
from jobs.models import Dispute
from jobs.serializers import DisputeSerializer


class DisputeViewSet(viewsets.ModelViewSet):
    queryset = Dispute.objects.all()
    serializer_class = DisputeSerializer
