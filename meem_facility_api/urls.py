from django.contrib import admin
from django.urls import include, path
from users.views.healthcheck_api_view import HealthCheckAPIView
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path("api/healthcheck/", HealthCheckAPIView.as_view(), name="healthcheck"),
    path("api/users/", include("users.urls")),
    path("api/inventories/", include("inventories.urls")),
]
