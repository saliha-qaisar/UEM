from enum import StrEnum


class LeavesTypesResponse(StrEnum):
    """
    Skill response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    LEAVES_TYPES_201_CREATION = "Leave Type created successfully."
    LEAVES_TYPES_400_CREATION_ERROR = "An error occurred while creating the Leave Type."
    LEAVES_TYPES_400_UPDATION_ERROR = "An error occurred while updating the Leave Type."
    LEAVES_TYPES_200_UPDATION = "Leave Type updated successfully."
    LEAVES_TYPES_400_DISABLED_ERROR = (
        "Partial update can only be used to update the status field."
    )
