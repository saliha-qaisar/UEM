from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action


from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.models import AssignedLeave
from users.models.employee import Employee
from users.serializers import AssignedLeaveSerializer
from users.permissions import IsAdminOrSuperAdmin
from rest_framework.response import Response
from rest_framework import status
from users.utils import format_serializer_errors
from rest_framework.filters import SearchFilter
from users.enums import AssignedLeavesResponse
from rest_framework.exceptions import PermissionDenied
from users.utils import clean_error_message, create_assigned_leaves
from users.views.employee_view import CustomPagination


class AssignedLeavesViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = AssignedLeave.objects.all()
    serializer_class = AssignedLeaveSerializer
    pagination_class = CustomPagination

    @action(detail=False, methods=["get"], url_path="get-assigned-leaves-of-employees")
    def get_assigned_leaves_of_employees(self, request, *args, **kwargs):
        try:
            employee_id = request.query_params.get("employee_id", None)
            if not employee_id:
                raise ValueError("employee_id is required")
            employee = Employee.objects.get(id=employee_id)

            assigned_leaves = AssignedLeave.objects.filter(employee=employee)
            page = self.paginate_queryset(assigned_leaves)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(assigned_leaves, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
