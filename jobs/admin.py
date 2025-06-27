from django.contrib import admin
from .models import (
    Shift,
    Calendar,
    Slot,
    SlotEmployee,
    Job,
    Booking,
    PackageJob,
    PackageJobHistory,
    Package,
    Plan,
    Subscription,
    Discount,
    Attachment,
    CategoryType,
    AllowedParentType,
    CategoryUnitPrice,
    Category,
    SegregationType,
    JobEmployee,
    Media,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "category_type", "is_active")
    search_fields = ("category_type", "description")
    list_filter = ("category_type", "is_active")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = (
        "calendar",
        "calendar__employee__first_name",
        "sunday",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
    )
    search_fields = (
        "calendar__year",
        "calendar__month",
        "calendar__employee__first_name",
    )
    list_filter = (
        "calendar__year",
        "calendar__month",
        "calendar__employee__first_name",
    )


admin.site.register(Calendar)
# admin.site.register(Shift)
admin.site.register(Slot)
admin.site.register(SlotEmployee)
admin.site.register(Job)
admin.site.register(JobEmployee)
admin.site.register(Booking)
admin.site.register(PackageJob)
admin.site.register(Package)
admin.site.register(Plan)
admin.site.register(PackageJobHistory)
admin.site.register(Subscription)
admin.site.register(Discount)
admin.site.register(Attachment)
admin.site.register(AllowedParentType)
admin.site.register(CategoryType)
admin.site.register(CategoryUnitPrice)
admin.site.register(SegregationType)
admin.site.register(Media)
