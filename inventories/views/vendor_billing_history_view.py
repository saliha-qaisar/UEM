from rest_framework import viewsets
from inventories.models import VendorBillingHistory
from inventories.serializers import VendorBillingHistorySerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class VendorBillingHistoryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = VendorBillingHistory.objects.all()
    serializer_class = VendorBillingHistorySerializer
