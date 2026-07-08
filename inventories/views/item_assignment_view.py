from django.db import transaction

from rest_framework import viewsets, status
from rest_framework.filters import SearchFilter
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated


from inventories.enums.delivery_mode import DeliveryMode
from inventories.enums.inventory_request_status import InventoryRequestStatus
from inventories.enums.item_assignment_status import ItemAssignmentStatus
from inventories.models import (
    ItemAssignment,
    InventoryRequest,
    Item,
    InventoryRequestItem,
)
from inventories.models.batch import Batch
from inventories.models.item_instance import ItemInstance

from inventories.serializers import (
    ItemAssignmentSerializer,
    InventoryDeliverySerializer,
)
from inventories.enums import ItemStatus, ItemAssignmentStatus
from inventories.utils import validate_inventory_post_data

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.enums.user_actions import GeneralActions
from users.models.coordinator import Coordinator
from users.models.employee import Employee
from users.permissions.availed_leave_permissions import IsAdminOrWorkerHimself
from users.permissions.user_permission import Modules
from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)
from users.utils.user_utility import get_user_from_token
from users.pagination import CustomPagination
from users.permissions import IsAdminOrSuperAdmin

from notifications.utils import (
    send_silent_notification_to_user,
    push_notification_to_user,
)
from jobs.utils import rejected_inventory_refund_task


@require_module_access(Modules.INVENTORY)
class ItemAssignmentViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemAssignment.objects.all()
    serializer_class = ItemAssignmentSerializer
    filter_backends = [SearchFilter]
    search_fields = [
        "item_instance__batch__batch_number",
        "item_instance__batch__item__name",
        "status",
    ]
    pagination_class = CustomPagination
    skip_module_access_actions = [
        "get-assigned-item-of-worke",
        "get-unused-item-of-worker",
    ]

    def get_permissions(self):
        if self.action in [GeneralActions.CREATE]:
            return [IsAdminOrSuperAdmin()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    rejected_items_data = []

                    post_data = request.data

                    validate_inventory_post_data(post_data)

                    inventory_request_id = post_data.get("inventory_request")
                    alloted_items = post_data.get("allocated_item", [])

                    delivery_worker_id = post_data.get("delivery_worker", None)

                    inventory_request = InventoryRequest.objects.filter(
                        id=int(inventory_request_id)
                    ).first()
                    items_assigned = []
                    user = get_user_from_token(request)
                    #### Checking if alloted items are empty means IR has been rejected from Coordinator Side.

                    if alloted_items == []:
                        inventory_request_items = (
                            inventory_request.inventory_request_items.all()
                        )
                        for inventory_request_item in inventory_request_items:
                            inventory_request_item.status = (
                                InventoryRequestStatus.REJECTED.value
                            )
                            inventory_request_item.save_with_user(user)

                        inventory_request.status = InventoryRequestStatus.REJECTED.value
                        inventory_request.save_with_user(user)

                    if alloted_items != []:
                        for alloted_item in alloted_items:
                            item_id = alloted_item.get("item")
                            item = Item.objects.get(id=item_id)
                            inventory_request_item = (
                                inventory_request.inventory_request_items.filter(
                                    item=item
                                ).first()
                            )
                            if not inventory_request_item:
                                raise Exception(
                                    f"Item {item.name} was not requested in this inventory request"
                                )
                            ordered_quantity_of_item = inventory_request_item.quantity

                            barcodes = alloted_item.get("barcodes")
                            item_batches_assigned = {}
                            for idx in barcodes:
                                requested_quantity = int(idx.get("quantity"))
                                batch_number = idx.get("barcode")

                                batch = Batch.objects.filter(
                                    batch_number=batch_number
                                ).first()
                                if not batch:
                                    raise Exception(
                                        f"For item {item.name}- barcode {batch_number}: Batch not found"
                                    )
                                available_quantity = batch.get_available_quantity()
                                if (
                                    requested_quantity < 0
                                    or requested_quantity > ordered_quantity_of_item
                                ):
                                    raise Exception(
                                        f"For item {item.name}- barcode {batch_number}: Allocated quantity can not be negative or greater than ordered quantity"
                                    )
                                if requested_quantity > available_quantity:
                                    raise Exception(
                                        f"For item {item.name}- barcode {batch_number}: Allocated quantity is greater than available quantity of this barcode"
                                    )

                                item_instances = ItemInstance.objects.filter(
                                    batch=batch, status=ItemStatus.UNASSIGNED.value
                                )[: int(requested_quantity)]

                                for item_instance in item_instances:
                                    item_assignment = {
                                        "inventory_request": inventory_request.id,
                                        "item_instance": item_instance.id,
                                    }
                                    if delivery_worker_id:
                                        item_assignment["status"] = (
                                            ItemAssignmentStatus.ASSIGNED_TO_DELIVERY.value
                                        )

                                    item_assigned_serializer = ItemAssignmentSerializer(
                                        data=item_assignment,
                                        context=self.get_serializer_context(),
                                    )
                                    if item_assigned_serializer.is_valid():
                                        item_assigned_serializer.save()
                                        item_instance.status = ItemStatus.ASSIGNED.value
                                        item_instance.save()

                                    else:
                                        raise Exception(
                                            format_serializer_errors(
                                                serializer=item_assigned_serializer
                                            )
                                        )

                                item_batches_assigned[batch] = len(item_instances)
                                batch.quantity -= len(item_instances)
                                batch.save()
                            inventory_request_item.accepted_quantity += sum(
                                item_batches_assigned.values()
                            )
                            inventory_request_item.status = (
                                InventoryRequestStatus.ASSIGNED_WORKER.value
                                if not delivery_worker_id
                                else InventoryRequestStatus.ASSIGNED_DELIVERY.value
                            )
                            user = Coordinator.objects.get(id=user.id)

                            inventory_request_item.approved_by = user
                            inventory_request_item.save_with_user(user=user)
                            items_assigned.append(
                                {item: sum(item_batches_assigned.values())}
                            )
                            rejected_number_items = (
                                inventory_request_item.quantity
                                - inventory_request_item.accepted_quantity
                            )
                            if rejected_number_items > 0:
                                rejected_items_data.append(
                                    {
                                        "inventory_request_item": inventory_request_item.id,
                                        "quantity": rejected_number_items,
                                        "unit_price": inventory_request_item.sale_price,
                                        "total_price": rejected_number_items
                                        * inventory_request_item.sale_price,
                                    }
                                )
                    if alloted_items != [] and not delivery_worker_id:

                        inventory_request.status = (
                            InventoryRequestStatus.ASSIGNED_WORKER.value
                        )
                        inventory_request.save_with_user(user=user)

                    if alloted_items != [] and delivery_worker_id:
                        delivery_worker = Employee.objects.get(id=delivery_worker_id)
                        inventory_delivery = {
                            "inventory_request": inventory_request.id,
                            "delivery_worker": delivery_worker.id,
                        }
                        delivery_worker_serializer = InventoryDeliverySerializer(
                            data=inventory_delivery,
                            context=self.get_serializer_context(),
                        )
                        if delivery_worker_serializer.is_valid(raise_exception=True):
                            inventory_delivery = delivery_worker_serializer.save()

                            inventory_request.status = (
                                InventoryRequestStatus.ASSIGNED_DELIVERY.value
                            )
                            inventory_request.save_with_user(user=user)

                        else:
                            raise Exception(
                                format_serializer_errors(
                                    serializer=delivery_worker_serializer
                                )
                            )
                    item_ids = inventory_request.inventory_request_items.values_list(
                        "item_id", flat=True
                    ).distinct()
                    item_ids_list = list(item_ids)
                    assigned_item_ids = [
                        list(item_dict.keys())[0].id for item_dict in items_assigned
                    ]

                    if len(assigned_item_ids) > 0:
                        push_notification_to_user(
                            user=inventory_request.employee,
                            title=" Inventory Assigned",
                            message=f"Inventory for job {inventory_request.job.id} - {inventory_request.job.segregation_type.category.name} job is assigned.",
                            type="INVENTORY_ASSIGNED",
                            data_id=inventory_request.job.id,
                        )

                    unassigned_item_ids = [
                        item_id
                        for item_id in item_ids_list
                        if item_id not in assigned_item_ids
                    ]
                    ##### reject Other In case of Partial assignment
                    for item_id in unassigned_item_ids:
                        inventory_request_item = InventoryRequestItem.objects.filter(
                            inventory_request=inventory_request, item=item_id
                        ).first()
                        inventory_request_item.status = (
                            InventoryRequestStatus.REJECTED.value
                        )
                        inventory_request_item.save_with_user(user=user)
                        rejected_quantity = (
                            inventory_request_item.quantity
                            - inventory_request_item.accepted_quantity
                        )
                        if rejected_quantity > 0:
                            rejected_items_data.append(
                                {
                                    "inventory_request_item": inventory_request_item.id,
                                    "quantity": rejected_quantity,
                                    "unit_price": inventory_request_item.sale_price,
                                    "total_price": rejected_quantity
                                    * inventory_request_item.sale_price,
                                }
                            )

                    items_instances_assigned = ItemAssignment.objects.filter(
                        inventory_request=inventory_request
                    )
                    if rejected_items_data:
                        rejected_inventory_refund_task.delay(
                            inventory_request_id=inventory_request.id,
                            rejected_inventory=rejected_items_data,
                            user_id=user.id,
                        )

                    return Response(
                        {
                            "data": ItemAssignmentSerializer(
                                items_instances_assigned, many=True
                            ).data,
                            "details": "Items assigned successfully",
                        },
                        status=status.HTTP_201_CREATED,
                    )

                except Exception as e:
                    transaction.set_rollback(True)
                    err_mess = clean_error_message(str(e))

                    return Response(
                        {"error": err_mess}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-assigned-item-of-worker",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def get_assigned_item_of_worker(self, request):
        try:
            employee_id = request.query_params.get("employee_id")

            items_instances_assigned = ItemAssignment.objects.filter(
                inventory_request__employee_id=employee_id,
                status__in=[
                    ItemAssignmentStatus.ASSIGNED.value,
                    ItemAssignmentStatus.UNUSED.value,
                ],
            )
            page = self.paginate_queryset(items_instances_assigned)
            if page is not None:
                return self.get_paginated_response(
                    ItemAssignmentSerializer(items_instances_assigned, many=True).data
                )

            return Response(
                ItemAssignmentSerializer(items_instances_assigned, many=True).data,
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-unused-item-of-worker",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def get_unused_item_of_worker(self, request):
        try:
            employee_id = request.query_params.get("employee_id")

            items_instances_assigned = ItemAssignment.objects.filter(
                inventory_request__employee_id=employee_id,
                status__in=[
                    ItemAssignmentStatus.UNUSED.value,
                    ItemAssignmentStatus.REQUESTED_RETURNED.value,
                ],
            )
            filtered_queryset = self.filter_queryset(items_instances_assigned)
            page = self.paginate_queryset(filtered_queryset)
            if page is not None:
                return self.get_paginated_response(
                    ItemAssignmentSerializer(items_instances_assigned, many=True).data
                )

            return Response(
                ItemAssignmentSerializer(filtered_queryset, many=True).data,
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
