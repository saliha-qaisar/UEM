from django.urls import path, include
from rest_framework.routers import DefaultRouter
from users.views import (
    ClientViewSet,
    CoordinatorViewSet,
    EmployeeViewSet,
    VendorViewSet,
    UserViewSet,
    OtpViewSet,
    SkillViewSet,
    ServiceProviderViewSet,
    LeaveTypeViewSet,
    PublicHolidayViewSet,
    AssignedLeaveViewSet,
    AvailedLeaveViewSet,
    AddressViewSet,
    ContactSupportViewSet,
    TapWebhookView,
    ServiceLocationViewSet,
    DesignationViewSet,
    ContractViewSet,
    PayrollViewSet,
    DashboardViewSet,
)


router = DefaultRouter()
router.register("client", ClientViewSet, basename="client")
router.register("coordinator", CoordinatorViewSet, basename="coordinator")
router.register("employee", EmployeeViewSet, basename="employee")
router.register("vendor", VendorViewSet, basename="vendor")
router.register("OTP", OtpViewSet, basename="OTP")
router.register("", UserViewSet, basename="logout")
router.register("skill", SkillViewSet, basename="skill")
router.register("service-provider", ServiceProviderViewSet, basename="serviceprovider")
router.register("leave-type", LeaveTypeViewSet, basename="leavetype")
router.register("public-holiday", PublicHolidayViewSet, basename="publicholiday")
router.register("assigned-leaves", AssignedLeaveViewSet, basename="assignedleaves")
router.register("avail-leaves", AvailedLeaveViewSet, basename="availleaves")
router.register("address", AddressViewSet, basename="address")
router.register("contact-support", ContactSupportViewSet, basename="contactsupport")
router.register("tap", TapWebhookView, basename="tapwebhook")
router.register("service-location", ServiceLocationViewSet, basename="servicelocation")
router.register("designation", DesignationViewSet, basename="designation")
router.register("contract", ContractViewSet, basename="contract")
router.register("payroll", PayrollViewSet, basename="payroll")
router.register("dashboard", DashboardViewSet, basename="dashboard")


urlpatterns = [
    path("", include(router.urls)),
]
