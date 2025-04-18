from django.db import transaction

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from datetime import date

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views.employee_view import CustomPagination
from users.enums.user_actions import GeneralActions
from users.utils import (
    format_serializer_errors,
    clean_error_message,
)


from inventories.permissions import (
    CanCreateInventoryRequest,
    CanViewPendingInventoryRequest,
)
from inventories.models import (
    InventoryRequest,
)
from inventories.serializers import (
    InventoryRequestSerializer,
    InventoryInvoiceSerializer,
    InventoryRequestItemSerializer,
)
from inventories.enums import InventoryRequestStatus


class InventoryRequestViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryRequest.objects.all()
    serializer_class = InventoryRequestSerializer
    pagination_class = CustomPagination

    # def get_permissions(self):
    #     action = self.action or self.action_map.get(self.request.method.lower())

    #     if action in [
    #         GeneralActions.CREATE,
    #     ]:
    #         return [IsAuthenticated(), CanCreateInventoryRequest()]
    #     if action == "get_pending_inventory_requests":
    #         return [IsAuthenticated(),CanViewPendingInventoryRequest()]

    #     return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    post_data = request.data
                    inventory_request_items = post_data.pop("inventory_items", None)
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
                            "inventory_request": inventory_request.id,
                            "invoice_date": date.today(),
                            "amount_due": total_price,
                        }

                        invoice_serializer = InventoryInvoiceSerializer(
                            data=inventory_request_invoice,
                            context=self.get_serializer_context(),
                        )
                        if invoice_serializer.is_valid():
                            invoice_serializer.save()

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

            inventory_request = InventoryRequest.objects.filter(
                status=InventoryRequestStatus.PAID.value
            )
            page = self.paginate_queryset(inventory_request)
            if page is not None:
                serializer = InventoryRequestSerializer(inventory_request, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = InventoryRequestSerializer(inventory_request, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
