from django import forms
from django.contrib import admin
from users.models import Client, Employee, Coordinator, Designation, Skill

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
                    "username",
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
                    "username",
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


class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = ["skills"]

    def clean_skills(self):
        skills = self.cleaned_data.get("skills")
        if not skills:  # If no skills selected
            raise forms.ValidationError("At least one skill must be selected.")
        return skills


class EmployeeAdmin(CustomUserAdmin):
    """
    Admin configuration for the Employee model, extending CustomUserAdmin.
    Adds employee-specific fields such as designation, salary details, and skills.
    """

    model = Employee
    form = EmployeeForm
    fieldsets = CustomUserAdmin.fieldsets + (
        (
            "Employee Info",
            {
                "fields": (
                    "designation",
                    "reporting_to",
                    "reporting_history",
                    "designation_history",
                    "skills",
                    "type",
                    "base_salary",
                    "per_job_pay",
                    "per_hour_pay",
                    "effective_date",
                    "effective_date_history",
                    "iqama_number",
                    "iqama_expiry_date",
                )
            },
        ),
    )
    add_fieldsets = CustomUserAdmin.add_fieldsets + (
        (
            "Employee Info",
            {
                "fields": (
                    "designation",
                    "reporting_to",
                    "reporting_history",
                    "designation_history",
                    "skills",
                    "type",
                    "base_salary",
                    "per_job_pay",
                    "per_hour_pay",
                    "effective_date",
                    "effective_date_history",
                    "iqama_number",
                    "iqama_expiry_date",
                )
            },
        ),
    )


class ClientAdmin(CustomUserAdmin):
    """
    Admin configuration for the Client model, inheriting from CustomUserAdmin.
    """

    model = Client
    fieldsets = CustomUserAdmin.fieldsets
    add_fieldsets = CustomUserAdmin.add_fieldsets


admin.site.register(Coordinator, CoordinatorAdmin)
admin.site.register(Employee, EmployeeAdmin)
admin.site.register(Client, ClientAdmin)
admin.site.register(Designation)
admin.site.register(Skill)
