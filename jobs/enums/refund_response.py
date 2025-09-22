from enum import StrEnum


class RefundResponse(StrEnum):
    """
    Refund response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    REFUND_400_CREATION_ERROR = "An error occurred while creating the refund."
    REFUND_400_SERVICE_CREATION_ERROR = (
        "An error occurred while creating the refund for the service."
    )
    REFUND_400_ADDITIONAL_HOURS_CREATION_ERROR = (
        "An error occurred while creating the refund for the additional hours"
    )
    REFUND_400_ADDITIONAL_SERVICES_CREATION_ERROR = (
        "An error occurred while creating the refund for the addtional services"
    )
    REFUND_400_INVENTORY_CREATION_ERROR = (
        "An error occurred while creating the refund for the inventories"
    )
    REFUND_400_STATUS_UPDATION_ERROR = (
        "An error occurred while updating the refund status."
    )
    REFUND_400_PROCESSING_ERROR = "An error occured while processing the refund."
    REFUND_400_LIST_ERROR = "An error occurred while fetching the refunds."
    REFUND_400_RETRIEVE_ERROR = "An error occurred while retrieving the refund."
    REFUND_400_INVALID_PROOF_PAYLOAD = "Invalid request payload format. Please upload at most three proofs for each refund item."

    REFUND_201_CREATION = "Refund created successfully."

    REFUND_200_STATUS_UPDATION = "Refund status updated succesfully."
    REFUND_200_PROCESSING = "Refund processed successfully."
