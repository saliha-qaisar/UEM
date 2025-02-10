from rest_framework import viewsets
from inventories.models import ItemAssignment
from inventories.serializers import ItemAssignmentSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication


class ItemAssignmentViewSet(viewsets.ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemAssignment.objects.all()
    serializer_class = ItemAssignmentSerializer
