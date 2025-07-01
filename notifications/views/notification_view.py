from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from notifications.models import Notification
from notifications.serializers import NotificationSerializer


from users.utils.serializers_utility import clean_error_message
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from jobs.utils import validate_request_keys


class NotificationView(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user)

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

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_as_read(self, request):
        try:

            self.get_queryset().update(is_read=True)

            return Response(
                {"details": "All notifications marked as read."},
                status=status.HTTP_200_OK,
            )

        except Exception as e:

            err_message = clean_error_message(str(e))

            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=False, methods=["post"], url_path="mark-selected-read")
    def mark_selected_as_read(self, request):
        try:
            validate_request_keys(request.data, ["ids"])
            ids = request.data.get("ids", [])
            if not isinstance(ids, list) or len(ids) == 0:
                raise Exception("Please provide a list of notification IDs.")

            self.get_queryset().filter(id__in=ids).update(is_read=True)
            return Response(
                {"details": "Selected notifications marked as read."},
                status=status.HTTP_200_OK,
            )
        except Exception as e:

            err_message = clean_error_message(str(e))

            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
