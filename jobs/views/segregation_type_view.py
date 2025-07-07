from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.permissions import IsAdminOrSuperAdmin

from jobs.models import SegregationType
from jobs.serializers import SegregationTypeSerializer


class SegregationTypeViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
    queryset = SegregationType.objects.all()
    serializer_class = SegregationTypeSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["skills"]
