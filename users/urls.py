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
    LeavesTypeViewSet,
    PublicHolidayViewSet,
    AssignedLeavesViewSet,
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
router.register("leave-type", LeavesTypeViewSet, basename="leavetype")
router.register("public-holiday", PublicHolidayViewSet, basename="publicholiday")
router.register("assigned-leaves", AssignedLeavesViewSet, basename="assignedleaves")

urlpatterns = [
    path("", include(router.urls)),
]
