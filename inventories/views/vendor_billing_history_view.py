from rest_framework import viewsets
from inventories.models import VendorBillingHistory
from inventories.serializers import VendorBillingHistorySerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class VendorBillingHistoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = VendorBillingHistory.objects.all()
    serializer_class = VendorBillingHistorySerializer
