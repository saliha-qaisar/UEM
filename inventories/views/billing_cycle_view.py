from rest_framework import viewsets
from inventories.models import BillingCycle
from inventories.serializers import BillingCycleSerializer


class BillingCycleViewSet(viewsets.ModelViewSet):
    queryset = BillingCycle.objects.all()
    serializer_class = BillingCycleSerializer
