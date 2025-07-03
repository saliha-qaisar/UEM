import json
from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from notifications.models import Notification
from notifications.serializers import NotificationSerializer


from users.utils.serializers_utility import clean_error_message
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.pagination import CustomPagination
from jobs.utils import validate_request_keys

from notifications.utils import send_silent_notification_to_user


class NotificationView(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        return self.queryset.filter(recipient=self.request.user)

    def has_permission(self, request, view):
        allowed_actions = ["list", "mark_all_as_read", "mark_selected_as_read"]
        return view.action in allowed_actions

    def list(self, request, *args, **kwargs):
        try:

            user = request.user

            notifications = Notification.objects.filter(
                recipient=user, is_read=False
            ).order_by("-created_at")

            serializer = self.get_serializer(notifications, many=True)

            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:

            err_message = clean_error_message(str(e))

            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=False, methods=["patch"], url_path="mark-all-read")
    def mark_all_as_read(self, request):
        try:

            queryset = self.get_queryset().filter(is_read=False)
            queryset.update(is_read=True)
            send_silent_notification_to_user(
                user=request.user, data_payload={"type": "notification_update"}
            )

            return Response(
                {"details": "All notifications marked as read."},
                status=status.HTTP_200_OK,
            )

        except Exception as e:

            err_message = clean_error_message(str(e))

            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=False, methods=["patch"], url_path="mark-selected-read")
    def mark_selected_as_read(self, request):
        try:
            validate_request_keys(request.data, ["ids"])
            ids = request.data.get("ids", [])
            if isinstance(ids, str):
                ids = json.loads(ids)

            if not isinstance(ids, list) or len(ids) == 0:
                raise Exception("Please provide a list of notification IDs")

            queryset = self.get_queryset().filter(
                id__in=ids, recipient=request.user, is_read=False
            )
            if len(queryset) == 0:
                raise Exception("No notifications found for the given IDs")
            queryset.update(is_read=True)

            send_silent_notification_to_user(
                user=request.user, data_payload={"type": "notification_update"}
            )
            updated_queryset = self.get_queryset().filter(
                id__in=ids, recipient=request.user
            )

            return Response(
                {
                    "details": "Selected notifications marked as read.",
                    "data": NotificationSerializer(updated_queryset, many=True).data,
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:

            err_message = clean_error_message(str(e))

            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
