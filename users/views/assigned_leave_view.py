from datetime import datetime
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status

from jobs.permissions.job_adds_on_permission import IsAdminOrWorkerHimself
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.models import AssignedLeave
from users.models.employee import Employee
from users.permissions.user_permission import Modules
from users.serializers import AssignedLeaveSerializer


from users.utils import clean_error_message
from users.pagination import CustomPagination


@require_module_access(Modules.LEAVES)
class AssignedLeaveViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = AssignedLeave.objects.all()
    serializer_class = AssignedLeaveSerializer
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in [
            "get_assigned_leaves_of_employees",
        ]:
            self.permission_classes = [IsAdminOrWorkerHimself]
        self.permission_classes = [IsAuthenticated]
        return super().get_permissions()

    @action(detail=False, methods=["get"], url_path="get-assigned-leaves-of-employees")
    def get_assigned_leaves_of_employees(self, request, *args, **kwargs):
        try:
            employee_id = request.query_params.get("employee_id", None)
            if not employee_id:
                raise ValueError("employee_id is required")
            employee = Employee.objects.get(id=employee_id)
            current_year = datetime.now().year

            assigned_leaves = AssignedLeave.objects.filter(
                employee=employee, year=current_year
            )
            page = self.paginate_queryset(assigned_leaves)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(assigned_leaves, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
