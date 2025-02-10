from rest_framework import viewsets
from inventories.models import BillingCycle
from inventories.serializers import BillingCycleSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class BillingCycleViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = BillingCycle.objects.all()
    serializer_class = BillingCycleSerializer
