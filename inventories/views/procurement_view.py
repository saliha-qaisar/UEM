from rest_framework import viewsets
from inventories.models import Procurement
from inventories.serializers import ProcurementSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ProcurementViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Procurement.objects.all()
    serializer_class = ProcurementSerializer
