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
    ReturnLineItem,
    ReturnOrder,
    ReturnOrderInvoice,
    ReturnOrderPayment,
    ItemCategory,
    InventoryRequest,
    InventoryRequestItem,
    InventoryDelivery,
    Batch,
)

from inventories.models.status_history import StatusHistory


@admin.register(InventoryRequest)
class InventoryRequestAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.save_with_user(user=request.user)


@admin.register(InventoryRequestItem)
class InventoryRequestItemAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.save_with_user(user=request.user)


@admin.register(StatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("content_object", "status", "changed_by", "changed_at")
    readonly_fields = ("changed_at",)


@admin.register(ItemInstance)
class ItemInstanceAdmin(admin.ModelAdmin):
    list_display = ("status", "serial_number", "batch")
    list_filter = ["status"]


@admin.register(InventoryDelivery)
class InventoryDeliveryAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.save_with_user(user=request.user)


admin.site.register(Inventory)
admin.site.register(Item)
admin.site.register(InventoryInvoice)
admin.site.register(ItemAssignment)
admin.site.register(PurchaseOrder)
admin.site.register(Procurement)
admin.site.register(InventoryDispute)
admin.site.register(OrderLineItem)
admin.site.register(InventoryPayment)
admin.site.register(ReturnLineItem)
admin.site.register(ReturnOrder)
admin.site.register(ReturnOrderInvoice)
admin.site.register(ReturnOrderPayment)
admin.site.register(ItemCategory)
admin.site.register(Batch)
