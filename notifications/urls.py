from rest_framework.routers import DefaultRouter
from notifications.views import FCMRegistrationView


router = DefaultRouter()
router.register(r"fcmregistration", FCMRegistrationView, basename="fcm_registration")


urlpatterns = router.urls
