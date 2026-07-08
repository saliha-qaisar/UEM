from enum import StrEnum


class AssignedLeavesResponse(StrEnum):
    """
    Assigned Leaves  response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    ASSIGNED_LEAVES_201_CREATION = "Assigned leaves created successfully."
