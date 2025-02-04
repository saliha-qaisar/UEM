from django.contrib import admin
from django import forms
from django.contrib.auth.password_validation import validate_password
from users.models import Client, Employee, Coordinator, Designation, Skill


class ClientCreationForm(forms.ModelForm):
    class Meta:
        model = Client
        exclude = ("username",)

    def clean_password(self):
        password = self.cleaned_data.get("password")
        validate_password(password, self.instance)
        return password

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.username = instance.email
        if self.cleaned_data.get("password"):
            instance.set_password(self.cleaned_data["password"])
        if commit:
            instance.save()
        return instance


class CoordinatorCreationForm(forms.ModelForm):
    class Meta:
        model = Coordinator
        exclude = ("username",)

    def clean_password(self):
        password = self.cleaned_data.get("password")
        validate_password(password, self.instance)
        return password

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.username = instance.email
        if self.cleaned_data.get("password"):
            instance.set_password(self.cleaned_data["password"])
        if commit:
            instance.save()
        return instance


class EmployeeCreationForm(forms.ModelForm):
    class Meta:
        model = Employee
        exclude = ("password",)

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.set_password(None)
        instance.username = instance.phone_number
        if commit:
            instance.save()
        return instance


class ClientAdmin(admin.ModelAdmin):
    form = ClientCreationForm

    def save_model(self, request, obj, form, change):
        if not change:
            validate_password(form.cleaned_data["password"], obj)
        super().save_model(request, obj, form, change)


class CoordinatorAdmin(admin.ModelAdmin):
    form = CoordinatorCreationForm

    def save_model(self, request, obj, form, change):
        if not change:
            validate_password(form.cleaned_data["password"], obj)
        super().save_model(request, obj, form, change)


class EmployeeAdmin(admin.ModelAdmin):
    form = EmployeeCreationForm

    def save_model(self, request, obj, form, change):
        if not change:
            obj.set_password(None)
        super().save_model(request, obj, form, change)


admin.site.register(Client, ClientAdmin)
admin.site.register(Coordinator, CoordinatorAdmin)
admin.site.register(Employee, EmployeeAdmin)
admin.site.register(Designation)
admin.site.register(Skill)
