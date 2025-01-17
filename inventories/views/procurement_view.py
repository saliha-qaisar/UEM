from rest_framework import viewsets
from inventories.models import Procurement
from inventories.serializers import ProcurementSerializer


class ProcurementViewSet(viewsets.ModelViewSet):
    queryset = Procurement.objects.all()
    serializer_class = ProcurementSerializer
