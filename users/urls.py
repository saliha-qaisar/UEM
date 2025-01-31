from django.urls import path, include
from rest_framework.routers import DefaultRouter
from users.views import (
    ClientViewSet,
    CoordinatorViewSet,
    EmployeeViewSet,
    VendorViewSet,
    LogoutViewSet
)

router = DefaultRouter()
router.register('client', ClientViewSet, basename='client')
router.register('coordinator', CoordinatorViewSet, basename='coordinator')
router.register('employee', EmployeeViewSet, basename='employee')
router.register('vendor', VendorViewSet, basename='vendor')
router.register('logout', LogoutViewSet, basename="logout")

urlpatterns = [
    path('', include(router.urls)),
]
