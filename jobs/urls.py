from rest_framework.routers import DefaultRouter
from jobs.views import (
    BookingViewSet,
    CalendarViewSet,
    ShiftViewSet,
    SlotViewSet,
    JobViewSet,
    CategoryTypeViewSet,
    CategoryViewSet,
    SegregationTypeViewSet,
    InvoiceViewSet,
    JobAddsOnViewSet,
    DisputeViewSet,
    RefundViewSet,
    PackageViewSet,
    SubscriptionViewSet,
)
from jobs.views.media_view import MediaViewSet

router = DefaultRouter()
router.register(r"bookings", BookingViewSet, basename="booking")
router.register(r"calendar", CalendarViewSet, basename="calendar")
router.register(r"shifts", ShiftViewSet, basename="shift")
router.register(r"slots", SlotViewSet, basename="slot")
router.register(r"categorytype", CategoryTypeViewSet, basename="categorytype")
router.register(r"category", CategoryViewSet, basename="category")
router.register(r"segregationtype", SegregationTypeViewSet, basename="segregationtype")
router.register(r"media", MediaViewSet, basename="media")
router.register(r"invoice", InvoiceViewSet, basename="invoice")
router.register(r"job_adds_on", JobAddsOnViewSet, basename="job_adds_on")
router.register(r"dispute", DisputeViewSet, basename="dispute")
router.register(r"refunds", RefundViewSet, basename="refunds")
router.register(r"packages", PackageViewSet, basename="package")
router.register(r"subscriptions", SubscriptionViewSet, basename="subscription")
router.register(r"", JobViewSet, basename="job")

urlpatterns = router.urls
