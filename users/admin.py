from django.contrib import admin
from users.models import Client, Employee, Coordinator, Designation, Skill


admin.site.register(Employee)
admin.site.register(Coordinator)
admin.site.register(Client)
admin.site.register(Designation)
admin.site.register(Skill)
