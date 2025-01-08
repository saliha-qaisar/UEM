from django.contrib import admin
from .models import Shift, Calendar, JobCategory, JobSubcategory, Slot, Job, Booking

admin.site.register(Calendar)
admin.site.register(Shift)
admin.site.register(JobCategory)
admin.site.register(JobSubcategory)
admin.site.register(Slot)
admin.site.register(Job)
admin.site.register(Booking)

# Register your models here.
