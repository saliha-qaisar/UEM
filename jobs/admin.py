from django.contrib import admin
from .models import (
    Shift,
    Calendar,
    JobCategory,
    JobSubcategory,
    Slot,
    Job,
    Booking,
    PackageJob,
    PackageJobHistory,
    Package,
    Plan,
    Subscription,
    LocationEntityType,
    AllowedParentType,
    Region,
    LocationEntity,
    Discount,
    Attachment,
)


class AllowedParentTypeInline(admin.TabularInline):
    """
    Inline admin for managing AllowedParentType relationships.
    """

    model = AllowedParentType
    fk_name = "parent_entity_type"
    extra = 0


class LocationEntityTypeAdmin(admin.ModelAdmin):
    """
    Admin for LocationEntityType with inline management of allowed_types.
    """

    inlines = [AllowedParentTypeInline]


admin.site.register(Calendar)
admin.site.register(Shift)
admin.site.register(JobCategory)
admin.site.register(JobSubcategory)
admin.site.register(Slot)
admin.site.register(Job)
admin.site.register(Booking)
admin.site.register(PackageJob)
admin.site.register(Package)
admin.site.register(Plan)
admin.site.register(PackageJobHistory)
admin.site.register(Subscription)
admin.site.register(Region)
admin.site.register(LocationEntity)
admin.site.register(LocationEntityType, LocationEntityTypeAdmin)

admin.site.register(Discount)
admin.site.register(Attachment)
