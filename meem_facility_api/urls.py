from django.contrib import admin
from django.urls import include, path

from users.views.healthcheck_api_view import HealthCheckAPIView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/healthcheck/", HealthCheckAPIView.as_view(), name="healthcheck"),
    path("api/users/", include("users.urls")),
    path("api/jobs/", include("jobs.urls")),
]
