from enum import StrEnum


class ContractResponse(StrEnum):
    """
    Contract response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    CONTRACT_400_CREATION_ERROR = "An error occurred while creating the contract."
    CONTRACT_201_CREATION = "Contract created successfully."

    CONTRACT_400_STATUS_UPDATION_ERROR = (
        "An error occurred while updating the contract status."
    )
    CONTRACT_200_STATUS_UPDATION = "Contract status updated successfully."

    CONTRACT_400_CLIENT_INFO_UPDATION_ERROR = (
        "An error occurred while updating the contract client information."
    )
    CONTRACT_200_CLIENT_INFO_UPDATION = (
        "Contract client information updated successfully."
    )

    CONTRACT_400_INSTALLMENTS_LIST_ERROR = (
        "An error occurred while fetching the contract installments."
    )
    CONTRACT_200_INSTALLMENTS_LIST = "Contract installments fetched successfully."

    CONTRACT_400_SERVICES_LIST_ERROR = (
        "An error occurred while fetching the contract services."
    )
    CONTRACT_200_SERVICES_LIST = "Contract services fetched successfully."

    CONTRACT_400_INSTALLMENT_STATUS_UPDATION_ERROR = (
        "An error occurred while updating the contract installment status."
    )
    CONTRACT_200_INSTALLMENT_STATUS_UPDATION = (
        "Contract installment status updated successfully."
    )
