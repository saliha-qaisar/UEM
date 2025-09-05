import os

from django.conf import settings
from django.contrib import admin
from rest_framework.routers import DefaultRouter
from users.views import TaskStatusViewSet
from django.urls import include, path, re_path
from django.views.static import serve

from users.views.healthcheck_api_view import HealthCheckAPIView
from django.views.generic import TemplateView

router = DefaultRouter()

router.register(r"task-status", TaskStatusViewSet, basename="task-status")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/healthcheck/", HealthCheckAPIView.as_view(), name="healthcheck"),
    path("api/users/", include("users.urls")),
    path("api/inventories/", include("inventories.urls")),
    path("api/jobs/", include("jobs.urls")),
    path("api/notifications/", include("notifications.urls")),
    path("api/", include(router.urls)),
    re_path(
        r"^\.well-known/(?P<path>.*)$",
        serve,
        {
            "document_root": os.path.join(settings.BASE_DIR, ".well-known"),
        },
    ),
    path("websocket/test/", TemplateView.as_view(template_name="index.html")),
]
