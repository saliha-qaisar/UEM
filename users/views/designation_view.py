from django.forms import ValidationError

from rest_framework.response import Response
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.models import Designation
from users.serializers import DesignationSerializer
from users.permissions import IsAdminOrSuperAdmin
from users.permissions.user_permission import Modules
from users.utils import (
    format_serializer_errors,
    clean_error_message,
)
from users.enums import GeneralActions
from users.pagination import CustomPagination


@require_module_access(Modules.DESIGNATION)
class DesignationViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Designation.objects.all()
    serializer_class = DesignationSerializer
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in [
            GeneralActions.CREATE,
            GeneralActions.UPDATE,
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.DESTROY,
            GeneralActions.Retrieve,
        ]:
            return []
        elif self.action == GeneralActions.List:
            self.permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
        return super().get_permissions()
