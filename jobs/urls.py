from rest_framework.routers import DefaultRouter
from jobs.views import BookingViewSet, CalendarViewSet, ShiftViewSet, SlotViewSet

router = DefaultRouter()
router.register(r"bookings", BookingViewSet, basename="booking")
router.register(r"calendar", CalendarViewSet, basename="calendar")
router.register(r"shifts", ShiftViewSet, basename="shift")
router.register(r"slots", SlotViewSet, basename="slot")


urlpatterns = router.urls
