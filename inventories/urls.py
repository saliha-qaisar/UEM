from django.urls import include, path
from rest_framework.routers import DefaultRouter

from inventories.views import (
    BatchViewSet,
    InventoryDeliveryViewSet,
    InventoryDisputeViewSet,
    InventoryInvoiceViewSet,
    InventoryPaymentViewSet,
    InventoryRequestViewSet,
    InventoryReturnRequestViewSet,
    InventoryViewSet,
    ItemAssignmentViewSet,
    ItemCategoryViewSet,
    ItemViewSet,
    OrderLineItemViewSet,
    ProcurementViewSet,
    PurchaseOrderViewSet,
    ReturnLineItemViewSet,
    ReturnOrderInvoiceViewSet,
    ReturnOrderPaymentViewSet,
    ReturnOrderViewSet,
)

router = DefaultRouter()

router.register("item", ItemViewSet, basename="item")
router.register("purchase-order", PurchaseOrderViewSet, basename="purchase-order")
router.register("order-line-item", OrderLineItemViewSet, basename="order-line-item")
router.register("procurement", ProcurementViewSet, basename="procurement")
router.register("inventory", InventoryViewSet, basename="inventory")
router.register("item-assignment", ItemAssignmentViewSet, basename="item-assignment")
router.register(
    "inventory-invoice", InventoryInvoiceViewSet, basename="inventory-invoice"
)
router.register(
    "inventory-dispute", InventoryDisputeViewSet, basename="inventory-dispute"
)
router.register(
    "inventory-payment", InventoryPaymentViewSet, basename="inventory-payment"
)
router.register("item-category", ItemCategoryViewSet, basename="item-category")
router.register("return-line-item", ReturnLineItemViewSet, basename="return-line-item")
router.register(
    "return-order-invoice", ReturnOrderInvoiceViewSet, basename="return-order-invoice"
)
router.register("return-order", ReturnOrderViewSet, basename="return-order")
router.register(
    "return-order-payment", ReturnOrderPaymentViewSet, basename="return-order-payment"
)
router.register("batch", BatchViewSet, basename="batch")
router.register(
    "inventory-request", InventoryRequestViewSet, basename="inventory-request"
)
router.register(
    "inventory-delivery", InventoryDeliveryViewSet, basename="inventory-delivery"
)
router.register(
    "inventory-return-request",
    InventoryReturnRequestViewSet,
    basename="inventory-return-request",
)

urlpatterns = [
    path("", include(router.urls)),
]
