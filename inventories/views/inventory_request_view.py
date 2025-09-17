from django.db import transaction
from django.db.models import Q

from django_filters.rest_framework import DjangoFilterBackend
from datetime import date

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError


from notifications.utils.push_notification_utils import push_notification_to_user
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.pagination import CustomPagination
from users.enums.user_actions import GeneralActions
from users.permissions.availed_leave_permissions import IsAdminOrWorkerHimself
from users.permissions.user_permission import Modules
from users.utils import (
    format_serializer_errors,
    clean_error_message,
)

from jobs.models import Job
from jobs.serializers import InventoryRequestInvoiceSerializer
from jobs.enums import InvoiceType
from inventories.permissions import (
    CanCreateInventoryRequest,
    CanViewPendingInventoryRequest,
)
from inventories.models import (
    InventoryRequest,
)
from inventories.serializers import (
    InventoryRequestSerializer,
    InventoryRequestItemSerializer,
)
from inventories.enums import InventoryRequestStatus, PaymentStatus
from inventories.filter_sets import (
    InventoryRequestItemSearchFilter,
    InventoryRequestFilter,
)
from notifications.utils import (
    send_silent_notification_to_user,
    push_real_time_notification_to_user,
)


@require_module_access(Modules.INVENTORY)
class InventoryRequestViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryRequest.objects.all()
    serializer_class = InventoryRequestSerializer
    filter_backends = [InventoryRequestItemSearchFilter, DjangoFilterBackend]
    filterset_class = InventoryRequestFilter
    skip_module_access_actions = ["create", "get_pending_inventory_requests"]

    pagination_class = CustomPagination

    def get_permissions(self):
        action = self.action or self.action_map.get(self.request.method.lower())

        if action in [
            GeneralActions.CREATE,
        ]:
            return [IsAuthenticated(), CanCreateInventoryRequest()]
        if action == "get_pending_inventory_requests":
            return [IsAuthenticated(), CanViewPendingInventoryRequest()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    post_data = request.data
                    inventory_request_items = post_data.pop("inventory_items", None)
                    job_id = post_data.get("job", None)
                    job = Job.objects.get(id=int(job_id))

                    serializer = InventoryRequestSerializer(
                        data=post_data, context=self.get_serializer_context()
                    )

                    if serializer.is_valid():
                        inventory_request = serializer.save()
                        total_price = 0
                        for item in inventory_request_items:

                            item_data = {
                                "inventory_request": inventory_request.id,
                                "item": item["item"],
                                "quantity": item["quantity"],
                                "sale_price": item["sale_price"],
                            }

                            item_serializer = InventoryRequestItemSerializer(
                                data=item_data, context=self.get_serializer_context()
                            )

                            if item_serializer.is_valid():

                                inventory_request_item_serializer = (
                                    item_serializer.save()
                                )

                                total_price += (
                                    inventory_request_item_serializer.sale_price
                                    * inventory_request_item_serializer.quantity
                                )

                            else:

                                raise Exception(
                                    format_serializer_errors(serializer=item_serializer)
                                )

                        inventory_request_invoice = {
                            "job": job.id,
                            "inventory_request": inventory_request.id,
                            "invoice_date": date.today(),
                            "invoice_type": InvoiceType.INVENTORY.value,
                            "service_price": total_price,
                            "tax_percentage": 15,
                            "total_amount": (
                                (total_price + (total_price * 0.15))
                                if total_price
                                else 0
                            ),
                        }

                        invoice_serializer = InventoryRequestInvoiceSerializer(
                            data=inventory_request_invoice,
                            context=self.get_serializer_context(),
                        )
                        if invoice_serializer.is_valid():
                            invoice_serializer.save()
                            client_payload = {
                                "data_id": str(job.id),
                                "type": "job_update",
                                "client_id": str(job.client.id),
                            }
                            transaction.on_commit(
                                lambda: send_silent_notification_to_user(
                                    user=job.client, data_payload=client_payload
                                )
                            )
                            transaction.on_commit(
                                lambda: push_notification_to_user(
                                    user=job.client,
                                    title="Inventory Payment Pending",
                                    message=f"Complete the payment for job {job.id} - {job.segregation_type.category.name} job.",
                                    type="INVENTORY_REQUEST_PAID",
                                    data_id=job.id,
                                )
                            )
                            transaction.on_commit(
                                lambda: push_real_time_notification_to_user(
                                    user=job.client,
                                    title="Inventory Payment Pending",
                                    body=f"Complete the payment for job {job.id} - {job.segregation_type.category.name} job.",
                                    type="INVENTORY_REQUEST_PAID",
                                    data_id=job.id,
                                )
                            )

                        else:
                            raise ValidationError(
                                format_serializer_errors(serializer=invoice_serializer)
                            )

                        response_serializer = InventoryRequestSerializer(
                            inventory_request, context=self.get_serializer_context()
                        )

                        return Response(
                            response_serializer.data, status=status.HTTP_201_CREATED
                        )

                    raise Exception(format_serializer_errors(serializer=serializer))

                except Exception as e:

                    transaction.set_rollback(True)
                    err_mess = clean_error_message(str(e))

                    return Response(
                        {"error": err_mess}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:

            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-pending-inventory-requests")
    def get_pending_inventory_requests(self, request, pk=None):
        """
        Get Pending inventory requests
        """
        try:
            inventory_requests = InventoryRequest.objects.filter(
                Q(
                    status__in=[
                        InventoryRequestStatus.PENDING_ASSIGNMENT.value,
                        InventoryRequestStatus.ASSIGNED_DELIVERY.value,
                        InventoryRequestStatus.ASSIGNED_WORKER.value,
                    ]
                )
                | Q(
                    status=InventoryRequestStatus.REJECTED.value,
                    inventory_invoice__status=PaymentStatus.PAID.value,
                )
            ).distinct()
            search_filter = InventoryRequestItemSearchFilter()
            inventory_request = search_filter.filter_queryset(
                request, inventory_requests, self
            )

            filterset = InventoryRequestFilter(request.GET, queryset=inventory_requests)
            inventory_request = filterset.qs

            page = self.paginate_queryset(inventory_request)
            if page is not None:
                serializer = InventoryRequestSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = InventoryRequestSerializer(inventory_request, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-pending-item-of-worker",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def get_pending_assignment_of_worker(self, request):
        try:
            employee_id = request.query_params.get("employee_id")
            search_query = request.query_params.get("search")
            if not employee_id:
                raise Exception("employee_id is required")

            inventory_requests = InventoryRequest.objects.filter(
                employee_id=employee_id,
                status__in=[
                    InventoryRequestStatus.PENDING_ASSIGNMENT.value,
                    InventoryRequestStatus.PENDING_PAYMENT.value,
                ],
            )

            items = []
            for inventory_request in inventory_requests:
                inventory_request_items = (
                    inventory_request.inventory_request_items.all()
                )
                for inventory_request_item in inventory_request_items:
                    assigned_item = {
                        "item_id": inventory_request_item.item.id,
                        "item_name": inventory_request_item.item.name,
                        "item_barcode": inventory_request_item.item.barcode,
                        "job": inventory_request_item.inventory_request.job.id,
                        "job_start_time": inventory_request_item.inventory_request.job.booking.start_time,
                        "job_date": inventory_request_item.inventory_request.job.booking.date,
                        "status": inventory_request_item.status,
                        "requested_quantity": inventory_request_item.quantity,
                    }
                    items.append(assigned_item)

            if search_query:
                search_query_lower = search_query.lower()
                items = [
                    item
                    for item in items
                    if search_query_lower in str(item["item_name"]).lower()
                    or search_query_lower in str(item["item_id"]).lower()
                    or search_query_lower in str(item["item_barcode"]).lower()
                ]

            page = self.paginate_queryset(items)
            if page is not None:
                return self.get_paginated_response(page)

            return Response(
                items,
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
