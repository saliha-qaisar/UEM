from django.contrib import admin
from django.forms import ValidationError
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
    Discount,
    Attachment,
    CategoryType,
    AllowedParentType,
    CategoryUnitPrice,
    Category,
    SegregationType,
)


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
admin.site.register(Discount)
admin.site.register(Attachment)
admin.site.register(AllowedParentType)
admin.site.register(CategoryType)
admin.site.register(CategoryUnitPrice)
admin.site.register(Category)
admin.site.register(SegregationType)
