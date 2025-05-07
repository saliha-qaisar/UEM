from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter

from inventories.models import InventoryDelivery, ItemAssignment
from inventories.serializers import InventoryDeliverySerializer
from inventories.filter_sets import InventoryDeliveryFilter
from inventories.enums import InventoryRequestStatus, ItemAssignmentStatus

from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from users.models.employee import Employee
from users.views.employee_view import CustomPagination
from users.utils import clean_error_message, format_serializer_errors


class InventoryDeliveryViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryDelivery.objects.all()
    serializer_class = InventoryDeliverySerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = InventoryDeliveryFilter
    search_fields = [
        "inventory_request__job__id",
        "inventory_request__job__segregation_type__name",
    ]
    pagination_class = CustomPagination

    @action(
        detail=False, methods=["get"], url_path="get-deliveries-against-delivery-worker"
    )
    def get_deliveries_against_delivery_worker(self, request, pk=None):
        try:
            delivery_worker_id = request.query_params.get("delivery_worker_id")
            if not delivery_worker_id or not delivery_worker_id.isdigit():
                return Response(
                    {"error": "delivery_worker_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            emp = Employee.objects.get(id=int(delivery_worker_id))

            deliveries = InventoryDelivery.objects.filter(delivery_worker=emp)
            status_filter = request.query_params.get("status")
            if status_filter:
                deliveries = deliveries.filter(status=status_filter)
            search_query = request.query_params.get("search")
            if search_query:
                deliveries = deliveries.filter(
                    Q(inventory_request__job__id__icontains=search_query)
                    | Q(
                        inventory_request__job__segregation_type__name__icontains=search_query
                    )
                )

            # Paginate the queryset
            page = self.paginate_queryset(deliveries)
            if page is not None:
                serializer = InventoryDeliverySerializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            # If pagination is not applied
            serializer = InventoryDeliverySerializer(deliveries, many=True)
            return Response(serializer.data)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["patch"], url_path="deliver-inventory")
    def deliver_inventory(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    inventory_delivery = self.get_object()
                    serializer = self.get_serializer(
                        inventory_delivery, data=request.data, partial=True
                    )
                    if serializer.is_valid():
                        instance = serializer.save()
                        instance.inventory_request.status = (
                            InventoryRequestStatus.ASSIGNED_WORKER.value
                        )
                        instance.inventory_request.save_with_user(request.user)

                        for (
                            item
                        ) in instance.inventory_request.inventory_request_items.filter(
                            status=InventoryRequestStatus.ASSIGNED_DELIVERY.value
                        ):
                            item.status = InventoryRequestStatus.ASSIGNED_WORKER.value
                            item.save_with_user(request.user)
                        for item_Assigned in ItemAssignment.objects.filter(
                            inventory_request=instance.inventory_request,
                            status=ItemAssignmentStatus.ASSIGNED_TO_DELIVERY.value,
                        ):
                            item_Assigned.status = ItemAssignmentStatus.ASSIGNED.value
                            item_Assigned.save_with_user(request.user)

                        return Response(serializer.data, status=status.HTTP_200_OK)
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
