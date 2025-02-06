import os

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from users.views.healthcheck_api_view import HealthCheckAPIView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/healthcheck/", HealthCheckAPIView.as_view(), name="healthcheck"),
    path("api/users/", include("users.urls")),
    path("api/jobs/", include("jobs.urls")),
    re_path(
        r"^\.well-known/(?P<path>.*)$",
        serve,
        {
            "document_root": os.path.join(settings.BASE_DIR, ".well-known"),
        },
    ),
]
