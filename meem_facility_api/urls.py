from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from users.views import TaskStatusViewSet
from users.views.healthcheck_api_view import HealthCheckAPIView


router = DefaultRouter()

router.register(r'task-status', TaskStatusViewSet, basename='task-status')

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/healthcheck/", HealthCheckAPIView.as_view(), name="healthcheck"),
    path("api/users/", include("users.urls")),
    path("api/jobs/", include("jobs.urls")),
    path("api/", include(router.urls)),
]
