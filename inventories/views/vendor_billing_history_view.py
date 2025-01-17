from rest_framework import viewsets
from inventories.models import VendorBillingHistory
from inventories.serializers import VendorBillingHistorySerializer


class VendorBillingHistoryViewSet(viewsets.ModelViewSet):
    queryset = VendorBillingHistory.objects.all()
    serializer_class = VendorBillingHistorySerializer
