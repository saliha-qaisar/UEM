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
    SegregationTypeViewSet,
    InvoiceViewSet,
    JobAddsOnViewSet,
    DisputeViewSet,
    RefundViewSet,
)
from jobs.views.media_view import MediaViewSet

router = DefaultRouter()
router.register(r"bookings", BookingViewSet, basename="booking")
router.register(r"calendar", CalendarViewSet, basename="calendar")
router.register(r"shifts", ShiftViewSet, basename="shift")
router.register(r"slots", SlotViewSet, basename="slot")
router.register(r"jobcategory", JobCategoryViewSet, basename="jobcategory")
router.register(r"jobsubcategory", JobSubCategoryViewSet, basename="jobsubcategory")
router.register(r"attachments", AttachmentViewSet, basename="attachment")
router.register(r"categorytype", CategoryTypeViewSet, basename="categorytype")
router.register(r"category", CategoryViewSet, basename="category")
router.register(r"segregationtype", SegregationTypeViewSet, basename="segregationtype")
router.register(r"media", MediaViewSet, basename="media")
router.register(r"invoice", InvoiceViewSet, basename="invoice")
router.register(r"job_adds_on", JobAddsOnViewSet, basename="job_adds_on")
router.register(r"dispute", DisputeViewSet, basename="dispute")
router.register(r"", JobViewSet, basename="job")  # new
router.register(r"refunds", RefundViewSet, basename="refund")

urlpatterns = router.urls
