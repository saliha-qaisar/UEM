from enum import StrEnum


class CoordinatorResponse(StrEnum):
    """
    Coordinator response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    COORDINATOR_201_CREATION = "Coordinator account has been successfully created."
    COORDINATOR_400_CREATION_ERROR = (
        "An error occurred while creating the coordinator account"
    )
