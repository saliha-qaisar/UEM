from django.urls import re_path
from .consumers import JobConsumer, JobEmployeeNotificationConsumer

# websocket_urlpatterns = [
#     re_path(r"ws/notifications/(?P<user_id>\d+)/$", JobConsumer.as_asgi()),

# ]

websocket_urlpatterns = [
    re_path(
        r"ws/notifications/(?P<user_id>\d+)/", JobEmployeeNotificationConsumer.as_asgi()
    ),
]
