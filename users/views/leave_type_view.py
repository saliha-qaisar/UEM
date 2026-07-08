from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import PermissionDenied

from django.db import transaction
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.utils import (
    clean_error_message,
    create_assigned_leaves,
    remove_assigned_leaves,
)
from users.utils import format_serializer_errors
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.constants.user import LEAVES_TYPE_PRIVATE_ACTIONS
from users.models import LeaveType
from users.serializers import LeaveTypeSerializer
from users.permissions import IsAdminOrSuperAdmin
from users.pagination import CustomPagination
from users.enums import LeavesTypesResponse, LeavesTypesStatus


@require_module_access(Modules.LEAVES)
class LeaveTypeViewSet(ModelViewSet):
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

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    serializer = self.get_serializer(data=request.data)
                    if serializer.is_valid():
                        serializer.save()
                        from users.models.employee import Employee

                        employees = Employee.objects.filter(is_active=True)
                        create_assigned_leaves(employees, [serializer.instance])
                        return Response(
                            {
                                "details": LeavesTypesResponse.LEAVES_TYPES_201_CREATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    instance = self.get_object()
                    serializer = self.get_serializer(instance, data=request.data)
                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": LeavesTypesResponse.LEAVES_TYPES_200_UPDATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            leave_status = request.data.get("status", None)
            if leave_status:
                updated_data = {"status": leave_status}
            else:
                raise Exception(LeavesTypesResponse.LEAVES_TYPES_400_DISABLED_ERROR)

            with transaction.atomic():
                try:
                    serializer = LeaveTypeSerializer(
                        data=updated_data, partial=True, instance=self.get_object()
                    )
                    if serializer.is_valid():
                        serializer.save()
                        from users.models.employee import Employee

                        if leave_status == LeavesTypesStatus.ACTIVE.value:

                            employees = Employee.objects.filter(is_active=True)
                            create_assigned_leaves(employees, [serializer.instance])
                        elif leave_status == LeavesTypesStatus.INACTIVE.value:
                            employees = Employee.objects.filter(is_active=True)
                            remove_assigned_leaves(employees, [serializer.instance])

                        return Response(
                            {
                                "details": LeavesTypesResponse.LEAVES_TYPES_200_UPDATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
