from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import ReturnOrderInvoice
from inventories.serializers import ReturnOrderInvoiceSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ReturnOrderInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ReturnOrderInvoice.objects.all()
    serializer_class = ReturnOrderInvoiceSerializer
