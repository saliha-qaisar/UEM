from django.contrib import admin
from inventories.models import (
    Inventory,
    Item,
    InventoryInvoice,
    ItemAssignment,
    PurchaseOrder,
    Procurement,
    InventoryDispute,
    InventoryInvoice,
    OrderLineItem,
    ItemInstance,
    InventoryPayment,
    ItemDeleteRequest,
    ReturnLineItem,
    ReturnOrder,
    ReturnOrderInvoice,
    ReturnOrderPayment,
    ItemSubcategory,
    ItemCategory,
)


admin.site.register(Inventory)
admin.site.register(Item)
admin.site.register(InventoryInvoice)
admin.site.register(ItemAssignment)
admin.site.register(PurchaseOrder)
admin.site.register(Procurement)
admin.site.register(InventoryDispute)
admin.site.register(OrderLineItem)
admin.site.register(ItemInstance)
admin.site.register(InventoryPayment)
admin.site.register(ItemDeleteRequest)
admin.site.register(ReturnLineItem)
admin.site.register(ReturnOrder)
admin.site.register(ReturnOrderInvoice)
admin.site.register(ReturnOrderPayment)
admin.site.register(ItemSubcategory)
admin.site.register(ItemCategory)
