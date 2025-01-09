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
)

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

# Register your models here.
