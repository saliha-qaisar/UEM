from enum import StrEnum


class DisputeResponse(StrEnum):
    """
    Dispute response to be used in the `details` field of the
    `Response` object returned by the API.
    """

    DISPUTE_201_CREATION = "Dispute created successfully."
    DISPUTE_400_CREATION_ERROR = "An error occurred while creating the dispute."
    DISPUTE_200_STATUS_UPDATION = "Dispute status has been successfully updated."
    DISPUTE_400_STATUS_UPDATION_ERROR = (
        "An error occurred while updating the dispute status."
    )
