from django.contrib import admin
from .models import Shift, Calendar, JobCategory, JobSubcategory, Slot

admin.site.register(Calendar)
admin.site.register(Shift)
admin.site.register(JobCategory)
admin.site.register(JobSubcategory)
admin.site.register(Slot)

# Register your models here.
