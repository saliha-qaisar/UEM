from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from users.constants.user import LEAVES_TYPE_PRIVATE_ACTIONS
from users.models import LeaveType
from users.serializers import LeaveTypeSerializer
from users.permissions import IsAdminOrSuperAdmin
from rest_framework.response import Response
from rest_framework import status
from users.utils import format_serializer_errors
from rest_framework.filters import SearchFilter
from users.enums import LeavesTypesResponse
from rest_framework.exceptions import PermissionDenied
from users.views.employee_view import CustomPagination


class LeavesTypeViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    filter_backends = [SearchFilter]
    search_fields = ["type", "count", "status", "payment"]
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in LEAVES_TYPE_PRIVATE_ACTIONS:
            return [IsAdminOrSuperAdmin()]
        elif self.action == "destroy":
            raise PermissionDenied(
                "You do not have permission to delete this resource."
            )
        else:
            return super().get_permissions()
