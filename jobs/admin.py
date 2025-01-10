from django.contrib import admin
from .models import (
    Shift,
    Calendar,
    JobCategory,
    JobSubcategory,
    Slot,
    Job,
    Booking,
    Service,
    Package,
    PackageHistory,
    Subscriber,
    Subscription,
    LocationEntityType,
    AllowedParentType,
    Region,
    LocationEntity,
    AllowedParentType,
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
admin.site.register(Service)
admin.site.register(Package)
admin.site.register(PackageHistory)
admin.site.register(Subscriber)
admin.site.register(Subscription)
admin.site.register(Region)
admin.site.register(LocationEntity)
admin.site.register(LocationEntityType, LocationEntityTypeAdmin)

# Register your models here.
