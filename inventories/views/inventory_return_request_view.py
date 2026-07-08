from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter

from inventories.models import InventoryReturnRequest, ItemAssignment
from inventories.serializers import InventoryReturnRequestSerializer
from inventories.enums import InventoryReturnStatus, ItemAssignmentStatus, ItemStatus
from inventories.filter_sets import (
    InventoryReturnRequestFilter,
    InventoryReturnRequestItemSearchFilter,
)
from inventories.permissions import CanRequestInventoryReturn
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions import IsAdminOrSuperAdmin
from users.pagination import CustomPagination
from users.permissions.user_permission import Modules
from users.utils import clean_error_message, format_serializer_errors
from users.enums import GeneralActions
from users.utils import get_user_from_token

from notifications.utils import (
    push_notification_to_coordinators,
    push_notification_to_user,
)


@require_module_access(Modules.INVENTORY)
class InventoryReturnRequestViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryReturnRequest.objects.all()
    serializer_class = InventoryReturnRequestSerializer
    filter_backends = [InventoryReturnRequestItemSearchFilter, DjangoFilterBackend]
    filterset_class = InventoryReturnRequestFilter

    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in [GeneralActions.CREATE]:
            permission_classes = [IsAuthenticated, CanRequestInventoryReturn]
        if self.action in [
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.List,
            GeneralActions.Retrieve,
        ]:
            permission_classes = [IsAdminOrSuperAdmin]
        elif self.action == GeneralActions.DESTROY:
            permission_classes = []
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    user = get_user_from_token(request=request)
                    item_assignments_ids = request.data.get("item_assignments", [])
                    returned_requests = []
                    for item in item_assignments_ids:
                        request_data = {"item_assignment": item}
                        item_assignment = ItemAssignment.objects.get(id=item)
                        if item_assignment.inventory_request.employee.id != user.id:
                            raise Exception("You are not allowed to return this item.")
                        if item_assignment.status == ItemAssignmentStatus.USED.value:
                            raise Exception("Item is already Used.")
                        return_request = InventoryReturnRequest.objects.filter(
                            item_assignment=item_assignment,
                            status__in=[InventoryReturnStatus.PENDING.value],
                        )
                        if return_request.exists():
                            raise Exception(
                                "You have already requested to return this item."
                            )

                        serializer = self.get_serializer(data=request_data)
                        if serializer.is_valid():
                            instance = serializer.save()

                            instance.item_assignment.status = (
                                ItemAssignmentStatus.REQUESTED_RETURNED.value
                            )
                            instance.item_assignment.save_with_user(request.user)
                            instance.save_with_user(request.user)

                            full_serializer_items = InventoryReturnRequestSerializer(
                                instance, context={"request": request}
                            )
                            push_notification_to_coordinators(
                                title="Inventory Return Request Received",
                                message=f"{user.first_name} has requested to return inventory.",
                                type="INVENTORY_RETURN_REQUEST",
                                data_id=instance.id,
                            )

                            returned_requests.append(full_serializer_items.data)

                        else:
                            raise Exception(
                                format_serializer_errors(serializer=serializer)
                            )

                    return Response(returned_requests, status=status.HTTP_201_CREATED)
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            transaction.set_rollback(True)

            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    request_status = request.data.get("status", None)
                    if not request_status:
                        raise Exception(
                            f"Status is required to approve/reject the return request."
                        )
                    instance = self.get_object()
                    if instance.status != InventoryReturnStatus.PENDING.value:
                        raise Exception("Return request is already approved/rejected.")
                    updated_data = {
                        "processed_by": request.user,
                        "status": request_status,
                    }

                    serializer = self.get_serializer(
                        instance, data=updated_data, partial=True
                    )
                    if serializer.is_valid():
                        updated_data = serializer.save()
                        if request_status == InventoryReturnStatus.RETURNED.value:
                            updated_data.item_assignment.status = (
                                ItemAssignmentStatus.RETURNED.value
                            )
                            updated_data.item_assignment.save_with_user(request.user)
                            updated_data.item_assignment.item_instance.status = (
                                ItemStatus.UNASSIGNED.value
                            )
                            updated_data.item_assignment.item_instance.save()
                            updated_data.item_assignment.item_instance.batch.quantity += (
                                1
                            )
                            updated_data.item_assignment.item_instance.batch.save()
                            push_notification_to_user(
                                user=updated_data.item_assignment.inventory_request.employee,
                                title="Inventory Returned",
                                message=f"Unused Inventory for {updated_data.item_assignment.inventory_request.job.id} - {updated_data.item_assignment.inventory_request.job.segregation_type.category.name} job is returned.",
                                type="INVENTORY_RETURN_REQUEST_APPROVED",
                                data_id=updated_data.id,
                            )
                        elif request_status == InventoryReturnStatus.NOT_RETURNED.value:
                            updated_data.item_assignment.status = (
                                ItemAssignmentStatus.UNUSED.value
                            )
                            updated_data.item_assignment.save_with_user(request.user)

                        full_serializer = self.get_serializer(updated_data)

                        return Response(full_serializer.data, status=status.HTTP_200_OK)
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
