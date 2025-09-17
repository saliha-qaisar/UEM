from django_filters.rest_framework import DjangoFilterBackend
from django.db import transaction

from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.filters import SearchFilter
from rest_framework.decorators import action


from inventories.filter_sets import PurchaseOrderFilter
from inventories.models import PurchaseOrder, OrderLineItem, InventoryInvoice, Item
from inventories.serializers import PurchaseOrderSerializer
from inventories.enums import OrderStatus

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.pagination import CustomPagination
from users.permissions.user_permission import Modules
from users.utils import format_serializer_errors, clean_error_message


@require_module_access(Modules.INVENTORY)
class PurchaseOrderViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = PurchaseOrder.objects.all()
    serializer_class = PurchaseOrderSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = PurchaseOrderFilter
    search_fields = [
        "order_number",
        "vendor__company_name",
        "line_items__item__name",
        "line_items__ordered_quantity",
        "order_date",
        "expected_delivery_date",
        "status",
    ]
    pagination_class = CustomPagination

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        try:
            purchase_order = self.get_object()
            serializer = self.get_serializer(
                purchase_order,
                data=request.data,
            )
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    purchase_order = self.get_object()
                    if purchase_order.status != OrderStatus.Pending.value:
                        raise Exception("You can only update pending order.")
                    vendor = request.data.get("vendor", None)
                    if not vendor:
                        raise Exception("Vendor is required.")
                    line_items_data = request.data.pop("line_items", None)
                    if line_items_data:
                        purchase_order.line_items.all().delete()
                        for line_item_data in line_items_data:
                            item = Item.objects.get(id=int(line_item_data["item"]))
                            OrderLineItem.objects.create(
                                purchase_order=purchase_order,
                                item=item,
                                ordered_quantity=line_item_data["ordered_quantity"],
                                buying_price=line_item_data["buying_price"],
                            )
                    else:
                        raise Exception(
                            "You can not create purchase order without items."
                        )
                    serializer = self.get_serializer(
                        purchase_order, data=request.data, partial=True
                    )

                    if serializer.is_valid():
                        serializer.save()
                        InventoryInvoice.objects.update(
                            purchase_order=purchase_order,
                            amount_due=purchase_order.total_amount,
                        )
                        return Response(serializer.data, status=status.HTTP_200_OK)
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

    @action(detail=True, methods=["patch"], url_path="receive-purchase-order")
    def receive_purchase_order(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    purchase_order = self.get_object()

                    if purchase_order.complete_purchase_order:
                        raise Exception(
                            "You can only receive inventory against completed order."
                        )
                    serializer = self.get_serializer(
                        purchase_order, data=request.data, partial=True
                    )
                    if serializer.is_valid():
                        serializer.save()

                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                    return Response(serializer.data, status=status.HTTP_200_OK)
                except Exception as e:
                    transaction.set_rollback(True)
                    return Response(
                        {
                            "error": f"{str(e)}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=["patch"], url_path="cancel-purchase-order")
    def cancel_purchase_order(self, request, pk=None):
        try:
            with transaction.atomic():
                try:
                    purchase_order = self.get_object()

                    if purchase_order.status != OrderStatus.Pending.value:
                        raise Exception("You can only cancel pending order.")
                    serializer = self.get_serializer(
                        purchase_order, data=request.data, partial=True
                    )
                    if serializer.is_valid():
                        serializer.save()

                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                    return Response(serializer.data, status=status.HTTP_200_OK)
                except Exception as e:
                    transaction.set_rollback(True)
                    return Response(
                        {
                            "error": f"{str(e)}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
