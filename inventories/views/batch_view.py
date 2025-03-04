from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import viewsets
from inventories.models import Batch
from inventories.serializers import BatchItemSerializer
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class BatchViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Batch.objects.all()
    serializer_class = BatchItemSerializer
