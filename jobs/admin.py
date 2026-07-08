from django.contrib import admin
from .models import (
    Shift,
    Calendar,
    Slot,
    SlotEmployee,
    Job,
    Booking,
    Package,
    Subscription,
    Discount,
    CategoryType,
    AllowedParentType,
    CategoryUnitPrice,
    Category,
    SegregationType,
    JobEmployee,
    Media,
    Invoice,
    Payment,
    JobAddsOnRequest,
    Dispute,
    Refund,
    RefundItem,
    RefundItemInstance,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "category_type", "is_active")
    search_fields = ("category_type", "description")
    list_filter = ("category_type", "is_active")


@admin.register(SlotEmployee)
class SlotEmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee__first_name",
        "slot__segregation_type__name",
        "slot__date",
        "slot__start_time",
        "slot__end_time",
    )
    search_fields = (
        "employee__first_name",
        "slot__segregation_type__name",
        "slot__date",
    )
    list_filter = (
        "employee__first_name",
        "slot__segregation_type__name",
        "slot__date",
        "slot__start_time",
        "slot__end_time",
    )


@admin.register(Slot)
class SlotAdmin(admin.ModelAdmin):
    list_display = (
        "employees__first_name",
        "segregation_type__name",
        "date",
        "start_time",
        "end_time",
    )
    search_fields = ("first_name", "segregation_type__name", "date")
    list_filter = (
        "employees__first_name",
        "segregation_type__name",
        "date",
        "start_time",
        "end_time",
    )
    ordering = ("date",)

    def get_employees(self, obj):
        return ", ".join([e.first_name for e in obj.employees.all()])

    get_employees.short_description = "Employees"


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = (
        "calendar",
        "calendar__employee__first_name",
        "sunday",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
    )
    search_fields = (
        "calendar__year",
        "calendar__month",
        "calendar__employee__first_name",
    )
    list_filter = (
        "calendar__year",
        "calendar__month",
        "calendar__employee__first_name",
    )


@admin.register(Calendar)
class CalendarAdmin(admin.ModelAdmin):
    list_display = (
        "employee__first_name",
        "year",
        "month",
        "week",
    )
    search_fields = (
        "employee__first_name",
        "year",
        "month",
        "week",
    )
    list_filter = (
        "employee__first_name",
        "year",
        "month",
        "week",
    )
    ordering = ("year", "month", "week")

    def employee_first_name(self, obj):
        return obj.employee.first_name

    employee_first_name.admin_order_field = "employee__first_name"
    employee_first_name.short_description = "Employee First Name"


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.save_with_user(user=request.user)


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    list_display = ("name", "plan_type", "status", "get_services")
    search_fields = ("name",)
    list_filter = ("plan_type", "status")

    def get_services(self, obj):
        services = obj.services.all().values_list("name", flat=True)
        return ", ".join(services) if services else "-"

    get_services.short_description = "Assigned Services"


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "job",
        "inventory_request",
        "add_on_request",
        "subscription",
        "status",
        "invoice_type",
        "invoice_date",
        "created_at",
    )
    search_fields = ("status", "invoice_type")
    list_filter = (
        "job",
        "inventory_request",
        "add_on_request",
        "subscription",
        "invoice_type",
    )


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "client__first_name",
        "status",
        "created_at",
        "subscription",
    )
    search_fields = ("name",)
    list_filter = ("status", "created_at")


@admin.register(JobEmployee)
class JobEmployeeAdmin(admin.ModelAdmin):
    list_display = ("job", "employee", "status")
    search_fields = ("job", "employee")
    list_filter = ("job", "employee", "status")


@admin.register(SegregationType)
class SegregationTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_active", "get_skills")
    search_fields = ("name", "category__name", "skills__name")
    list_filter = ("category", "is_active")

    def get_skills(self, obj):
        return ", ".join([skill.name for skill in obj.skills.all()])

    get_skills.short_description = "Skills"


admin.site.register(RefundItem)
admin.site.register(RefundItemInstance)


admin.site.register(Booking)
# admin.site.register(Package)

admin.site.register(Subscription)
admin.site.register(Discount)
admin.site.register(AllowedParentType)
admin.site.register(CategoryType)
admin.site.register(CategoryUnitPrice)
admin.site.register(Media)

admin.site.register(Payment)
admin.site.register(JobAddsOnRequest)
admin.site.register(Dispute)
