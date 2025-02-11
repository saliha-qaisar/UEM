from rest_framework import viewsets
from inventories.models import BillingCycle
from inventories.serializers import BillingCycleSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class BillingCycleViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = BillingCycle.objects.all()
    serializer_class = BillingCycleSerializer
