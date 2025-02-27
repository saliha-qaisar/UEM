from enum import StrEnum


class TaskResponse(StrEnum):
    """
    Task response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    TASK_400_QUERY_PARAMS = "Task ID is required."
    TASK_200_STATUS_RETERIVE = "Task status retrieved successfully."
