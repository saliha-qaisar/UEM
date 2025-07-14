from celery.result import AsyncResult
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.authentications import UserLoggedInAuthentication
from users.enums import TaskResponse
from users.permissions import CustomUserPermission


class TaskStatusViewSet(viewsets.ViewSet):
    """
    ViewSet to check the status of a Celery task.
    """

    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]

    @action(detail=False, methods=["get"], url_path="check", url_name="check-status")
    def check_status(self, request):
        """
        Check the status of a Celery task.
        Request Example: GET /api/task-status/check/?task_id=<task_id>
        """

        task_id = request.query_params.get("task_id")

        if not task_id:
            return Response(
                {"error": TaskResponse.TASK_400_QUERY_PARAMS},
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = AsyncResult(task_id)

        response_data = {
            "task_id": task_id,
            "status": result.status,
            "errors": result.result,
        }

        if result.status == "FAILURE":
            response_data["error"] = str(result.result)

        return Response(
            {"details": TaskResponse.TASK_200_STATUS_RETRIEVE, "data": response_data},
            status=status.HTTP_200_OK,
        )
