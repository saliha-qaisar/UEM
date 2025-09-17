from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions import IsAdminOrSuperAdmin

from jobs.models import SegregationType
from jobs.serializers import SegregationTypeSerializer
from users.permissions.user_permission import Modules


@require_module_access(Modules.CATEGORY)
class SegregationTypeViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
    queryset = SegregationType.objects.all()
    serializer_class = SegregationTypeSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["skills"]
    skip_module_access_actions = ["list"]
