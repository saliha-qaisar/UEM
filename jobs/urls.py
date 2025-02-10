from rest_framework.routers import DefaultRouter
from jobs.views import (
    BookingViewSet,
    CalendarViewSet,
    ShiftViewSet,
    SlotViewSet,
    JobCategoryViewSet,
    JobViewSet,
    JobSubCategoryViewSet,
    AttachmentViewSet,
    CategoryTypeViewSet,
    CategoryViewSet,
)

router = DefaultRouter()
router.register(r"bookings", BookingViewSet, basename="booking")
router.register(r"calendar", CalendarViewSet, basename="calendar")
router.register(r"shifts", ShiftViewSet, basename="shift")
router.register(r"slots", SlotViewSet, basename="slot")
router.register(r"jobcategory", JobCategoryViewSet, basename="jobcategory")
router.register(r"jobsubcategory", JobSubCategoryViewSet, basename="jobsubcategory")
router.register(r"jobs", JobViewSet, basename="job")
router.register(r"attachments", AttachmentViewSet, basename="attachment")
router.register(r"categorytype", CategoryTypeViewSet, basename="categorytype")
router.register(r"category", CategoryViewSet, basename="category")

urlpatterns = router.urls
