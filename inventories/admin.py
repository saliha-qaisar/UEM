from django.contrib import admin
from inventories.models import (
    Vendor,
    Inventory,
    Item,
    InventoryInvoice,
    ItemAssignment,
    PurchaseOrder,
    Procurement,
    BillingCycle,
    InventoryDispute,
    InventoryInvoice,
    OrderLineItem,
    VendorBillingHistory,
    ItemTurnover,
    ItemInstance,
    InventoryPayment,
    SoftDeleteRequest,
)


admin.site.register(Vendor)
admin.site.register(Inventory)
admin.site.register(Item)
admin.site.register(InventoryInvoice)
admin.site.register(ItemAssignment)
admin.site.register(PurchaseOrder)
admin.site.register(Procurement)
admin.site.register(BillingCycle)
admin.site.register(InventoryDispute)
admin.site.register(OrderLineItem)
admin.site.register(VendorBillingHistory)
admin.site.register(ItemTurnover)
admin.site.register(ItemInstance)
admin.site.register(InventoryPayment)
admin.site.register(SoftDeleteRequest)
