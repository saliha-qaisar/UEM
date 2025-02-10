from django.urls import path, include
from rest_framework.routers import DefaultRouter
from inventories.views import (
    ItemViewSet,
    PurchaseOrderViewSet,
    OrderLineItemViewSet,
    VendorBillingHistoryViewSet,
    ItemTurnoverViewSet,
    VendorViewSet,
    ProcurementViewSet,
    InventoryViewSet,
    BillingCycleViewSet,
    ItemAssignmentViewSet,
    InventoryInvoiceViewSet,
    InventoryDisputeViewSet,
    InventoryPaymentViewSet,
    ItemCategoryViewSet,
)

router = DefaultRouter()

router.register('item', ItemViewSet, basename='item')
router.register('purchase_order', PurchaseOrderViewSet, basename='purchase_order')
router.register('order_line_item', OrderLineItemViewSet, basename='order_line_item')
router.register(
    'vendor_billing_history',
    VendorBillingHistoryViewSet,
    basename='vendor_billing_history',
)
router.register('item_turnover', ItemTurnoverViewSet, basename='item_turnover')
router.register('vendor', VendorViewSet, basename='vendor')
router.register('procurement', ProcurementViewSet, basename='procurement')
router.register('inventory', InventoryViewSet, basename='inventory')
router.register('billing_cycle', BillingCycleViewSet, basename='billing_cycle')
router.register('item_assignment', ItemAssignmentViewSet, basename='item_assignment')
router.register(
    'inventory_invoice', InventoryInvoiceViewSet, basename='inventory_invoice'
)
router.register(
    'inventory_dispute', InventoryDisputeViewSet, basename='inventory_dispute'
)
router.register(
    'inventory_payment', InventoryPaymentViewSet, basename='inventory_payment'
)
router.register('item_category', ItemCategoryViewSet, basename='item_category')


urlpatterns = [
    path('', include(router.urls)),
]
