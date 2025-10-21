from django import forms
from django.contrib import admin
from users.models import (
    Client,
    Employee,
    Coordinator,
    Designation,
    Skill,
    Vendor,
    ServiceProvider,
    Address,
    Holiday,
    LeaveType,
    AssignedLeave,
    AvailedLeave,
    UserToken,
    ContactSupport,
    ServiceLocation,
    ContractClient,
    Contract,
    ContractServices,
    ContractInstallment,
)
from django.contrib.auth.password_validation import validate_password

from leaflet.admin import LeafletGeoAdmin
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin


class CustomUserAdmin(UserAdmin):
    """
    A custom user admin configuration for all user models. Inherits from Django's UserAdmin
    and defines the list display, search fields, and fieldsets for managing user-related models.
    """

    list_display = ["email", "first_name", "last_name", "phone_number", "status"]
    search_fields = ["email", "first_name", "last_name", "phone_number", "status"]
    ordering = ["email"]

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Personal Info",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "phone_number",
                    "profile_picture",
                    "date_of_birth",
                    "gender",
                    "status",
                    "is_logged_in",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_blocked",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "phone_number",
                    "profile_picture",
                    "date_of_birth",
                    "gender",
                    "status",
                    "is_logged_in",
                    "is_staff",
                    "is_superuser",
                    "is_active",
                    "is_blocked",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
    )
    filter_horizontal = ()


class CoordinatorAdmin(CustomUserAdmin):
    """
    Admin configuration for the Coordinator model.
    """

    model = Coordinator
    fieldsets = CustomUserAdmin.fieldsets + (
        (
            "Coordinator Info",
            {"fields": ("designation", "designation_history")},
        ),
    )
    add_fieldsets = CustomUserAdmin.add_fieldsets + (
        (
            "Coordinator Info",
            {"fields": ("designation", "designation_history")},
        ),
    )
    list_display = (
        "email",
        "first_name",
        "phone_number",
        "status",
        "designation__name",
    )

    def save_model(self, request, obj, form, change):
        """Assign email as username for Coordinators."""
        obj.username = obj.email
        super().save_model(request, obj, form, change)


class EmployeeCreationForm(forms.ModelForm):
    class Meta:
        model = Employee
        exclude = (
            "password",
            "username",
            "email",
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.set_password(None)
        instance.username = instance.phone_number
        if commit:
            instance.save()
        return instance


class ServiceProviderCreationForm(forms.ModelForm):
    class Meta:
        model = ServiceProvider
        exclude = (
            "password",
            "username",
            "email",
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.set_password(None)
        instance.username = instance.phone_number
        if commit:
            instance.save()
        return instance


class ClientCreationForm(forms.ModelForm):
    class Meta:
        model = Client
        exclude = (
            "password",
            "username",
            "email",
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.set_password(None)
        instance.username = instance.phone_number
        if commit:
            instance.save()
        return instance


class EmployeeAdmin(admin.ModelAdmin):
    form = EmployeeCreationForm

    def save_model(self, request, obj, form, change):
        if not change:
            obj.set_password(None)
        super().save_model(request, obj, form, change)


class ServiceProviderAdmin(admin.ModelAdmin):
    form = ServiceProviderCreationForm

    def save_model(self, request, obj, form, change):
        if not change:
            obj.set_password(None)
        super().save_model(request, obj, form, change)


class ClientAdmin(admin.ModelAdmin):
    form = ClientCreationForm

    def save_model(self, request, obj, form, change):
        if not change:
            obj.set_password(None)
        super().save_model(request, obj, form, change)


@admin.register(ServiceLocation)
class ServiceLocationAdmin(LeafletGeoAdmin):
    list_display = ("title", "city", "district")


@admin.register(AssignedLeave)
class AssignedLeaveAdmin(admin.ModelAdmin):
    list_display = (
        "leave_type__type",
        "employee__first_name",
        "year",
    )
    search_fields = (
        "leave_type__type",
        "employee__first_name",
        "year",
    )
    list_filter = (
        "leave_type__type",
        "employee__first_name",
        "year",
    )


@admin.register(UserToken)
class UserTokenAdmin(admin.ModelAdmin):
    list_display = (
        "user__id",
        "user",
        "token",
    )
    search_fields = (
        "user",
        "token",
    )
    list_filter = (
        "user",
        "token",
    )


admin.site.register(Coordinator, CoordinatorAdmin)
admin.site.register(Employee, EmployeeAdmin)
admin.site.register(Client, ClientAdmin)
admin.site.register(Vendor)
admin.site.register(Designation)
admin.site.register(Skill)
admin.site.register(ServiceProvider, ServiceProviderAdmin)
admin.site.register(Address)
admin.site.register(Holiday)
admin.site.register(LeaveType)
admin.site.register(AvailedLeave)

admin.site.register(ContactSupport)
admin.site.register(ContractClient)
admin.site.register(Contract)
admin.site.register(ContractServices)


@admin.register(ContractInstallment)
class ContractPaymentAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.save_with_user(user=request.user)
