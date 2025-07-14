from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from inventories.models import ReturnOrderPayment
from inventories.serializers import ReturnOrderPaymentSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ReturnOrderPaymentViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ReturnOrderPayment.objects.all()
    serializer_class = ReturnOrderPaymentSerializer
