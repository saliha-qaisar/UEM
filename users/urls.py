from django.urls import path, include
from rest_framework.routers import DefaultRouter
from users.views import (
    ClientViewSet,
    CoordinatorViewSet,
    EmployeeViewSet,
    VendorViewSet,
    LogoutViewSet,
    OtpViewSet,
    SkillViewSet,
)

router = DefaultRouter()
router.register("client", ClientViewSet, basename="client")
router.register("coordinator", CoordinatorViewSet, basename="coordinator")
router.register("employee", EmployeeViewSet, basename="employee")
router.register("vendor", VendorViewSet, basename="vendor")
router.register("OTP", OtpViewSet, basename="OTP")
router.register("", LogoutViewSet, basename="logout")
router.register("skill", SkillViewSet, basename="skill")

urlpatterns = [
    path("", include(router.urls)),
]
