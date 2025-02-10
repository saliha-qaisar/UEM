from rest_framework import viewsets
from inventories.models import Procurement
from inventories.serializers import ProcurementSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class ProcurementViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Procurement.objects.all()
    serializer_class = ProcurementSerializer
