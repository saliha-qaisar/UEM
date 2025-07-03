from rest_framework.routers import DefaultRouter
from notifications.views import FCMRegistrationView, NotificationView


router = DefaultRouter()
router.register(r"fcmregistration", FCMRegistrationView, basename="fcm_registration")
router.register(r"", NotificationView, basename="notification")


urlpatterns = router.urls
