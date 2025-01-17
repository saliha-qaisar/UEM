from rest_framework import viewsets
from inventories.models import ItemAssignment
from inventories.serializers import ItemAssignmentSerializer


class ItemAssignmentViewSet(viewsets.ModelViewSet):
    queryset = ItemAssignment.objects.all()
    serializer_class = ItemAssignmentSerializer
