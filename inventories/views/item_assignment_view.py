from rest_framework import viewsets
from inventories.models import ItemAssignment
from inventories.serializers import ItemAssignmentSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class ItemAssignmentViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemAssignment.objects.all()
    serializer_class = ItemAssignmentSerializer
