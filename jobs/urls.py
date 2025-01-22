from rest_framework.routers import DefaultRouter
from jobs.views import (
    BookingViewSet,
    CalendarViewSet,
    ShiftViewSet,
    SlotViewSet,
    JobCategoryViewSet,
    JobSubCategoryViewSet,
)

router = DefaultRouter()
router.register(r"bookings", BookingViewSet, basename="booking")
router.register(r"calendar", CalendarViewSet, basename="calendar")
router.register(r"shifts", ShiftViewSet, basename="shift")
router.register(r"slots", SlotViewSet, basename="slot")
router.register(r"jobcategory", JobCategoryViewSet, basename="jobcategory")
router.register(r"jobsubcategory", JobSubCategoryViewSet, basename="jobsubcategory")


urlpatterns = router.urls
