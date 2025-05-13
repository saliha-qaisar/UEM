from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from jobs.models import SegregationType
from jobs.serializers import SegregationTypeSerializer


class SegregationTypeViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = SegregationType.objects.all().filter(is_active=True)
    serializer_class = SegregationTypeSerializer
