from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db import transaction

from jobs.enums import RefundType
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from jobs.models import Refund, Job
from inventories.models.item_assignment import ItemAssignment, ItemAssignmentStatus
from jobs.serializers.refund_serializer import RefundableItemSerializer

from jobs.utils.refund_utility import (
    get_refundable_unused_inventory,
    get_refundable_used_inventory,
)


class RefundViewSet(ModelViewSet):
    queryset = Refund.objects.all()
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=["get"], url_path="unused-refundable-items")
    def unused_refundable_items(self, request, pk=None):
        """Get unused inventory items that can be refunded for a job"""

        job = get_object_or_404(Job, pk=pk)
        refundable_items = get_refundable_unused_inventory(job)
        serializer = RefundableItemSerializer(refundable_items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="used-refundable-items")
    def used_refundable_items(self, request, pk=None):
        """Get used inventory items that can be refunded for a job"""

        job = get_object_or_404(Job, pk=pk)
        used_items = get_refundable_used_inventory(job)
        serializer = RefundableItemSerializer(used_items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="item-refund")
    def refund_item(self, request, pk=None):
        """Refund a specific inventory item"""
        item_assignment = get_object_or_404(ItemAssignment, pk=pk)

        if hasattr(item_assignment, "refund"):
            return Response(
                {"error": "This item is already refunded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if item_assignment.status not in [
            ItemAssignmentStatus.USED.value,
            ItemAssignmentStatus.UNUSED.value,
        ]:
            return Response(
                {"error": "This item is not eligible for refund."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refund = Refund.objects.create(
            job=item_assignment.inventory_request.job,
            item_assignment=item_assignment,
            refund_type=RefundType.INVENTORY.value,
            reason=request.data.get(
                "reason",
                (
                    "Unused Inventory"
                    if item_assignment.status == ItemAssignmentStatus.UNUSED.value
                    else "Used Inventory"
                ),
            ),
            amount=item_assignment.item_instance.batch.item.unit_price,
        )

        return Response(
            {"message": "Refund created successfully.", "refund_id": refund.id},
            status=status.HTTP_201_CREATED,
        )
