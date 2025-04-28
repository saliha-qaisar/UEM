from rest_framework import viewsets, status
from inventories.models import InventoryInvoice
from inventories.serializers import InventoryInvoiceSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views.employee_view import CustomPagination
from users.utils import clean_error_message


class InventoryInvoiceViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = InventoryInvoice.objects.all()
    serializer_class = InventoryInvoiceSerializer
    pagination_class = CustomPagination

    @action(
        detail=False, methods=["get"], url_path="get-invoices-against-purchase-order"
    )
    def get_invoices(self, request):
        try:
            purchase_order_id = request.query_params.get("purchase_order_id")
            invoices = InventoryInvoice.objects.filter(
                purchase_order__id=purchase_order_id
            )
            return Response(
                {"data": InventoryInvoiceSerializer(instance=invoices, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
