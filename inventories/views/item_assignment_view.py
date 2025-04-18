from rest_framework import viewsets, status
from inventories.models import ItemAssignment, InventoryRequest
from inventories.models.batch import Batch
from inventories.models.item_instance import ItemInstance
from inventories.serializers import ItemAssignmentSerializer
from inventories.enums import ItemStatus
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.renderers.custom_response import Response
from users.utils.serializers_utility import clean_error_message


class ItemAssignmentViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemAssignment.objects.all()
    serializer_class = ItemAssignmentSerializer

    def create(self, request, *args, **kwargs):
        # TODO: Approved By Admin, for return line item
        try:
            post_data = request.data
            assigned_quantity = post_data.get("quantity")

            batch_number = post_data.pop("barcode", None)

            if not batch_number:
                raise Exception("Bar code is required")

            batch = Batch.objects.filter(batch_number=batch_number).first()

            ordered_item = batch.item

            inventory_request = InventoryRequest.objects.filter(
                id=int(post_data["inventory_request"])
            ).first()

            inventory_request_items = inventory_request.inventory_request_items.filter(
                item=ordered_item
            ).first()

            requested_quantity_of_item = inventory_request_items.quantity

            batch_available_quantity = batch.get_available_quantity()

            if batch_available_quantity == 0:
                raise Exception("Item is out of stock")
            if (
                post_data["quantity"] > batch_available_quantity
                or post_data["quantity"] < 0
                or post_data["quantity"] == None
                or post_data["quantity"] > requested_quantity_of_item
            ):
                raise Exception("Quantity is not valid")
            item_instances = ItemInstance.objects.filter(
                batch=batch, status=ItemStatus.UNASSIGNED.value
            )[: int(post_data["quantity"])]
            for item_instance in item_instances:
                item_allocation = {
                    "inventory_request": inventory_request,
                    "item": item_instance,
                }
                item_assigned = ItemAssignment.objects.create(**item_allocation)
                item_instance.status = ItemStatus.ASSIGNED.value
                item_instance.save()

            item_allocation = {
                "inventory_request": inventory_request.id,
                "item": ordered_item.id,
                "quantity": post_data["quantity"],
            }

        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
