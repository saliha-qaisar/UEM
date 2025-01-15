from django.contrib import admin
from users.models import Client, Employee, Coordinator, Designation, Skill, Address


admin.site.register(Employee)
admin.site.register(Coordinator)
admin.site.register(Client)
admin.site.register(Designation)
admin.site.register(Skill)
admin.site.register(Address)
