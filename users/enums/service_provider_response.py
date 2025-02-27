from enum import StrEnum


class ServiceProviderResponse(StrEnum):
    """
    Service_Provider response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    SERVICE_PROVIDER_400_CREATION_ERROR = (
        "An error occurred while creating the Service provider account."
    )
    SERVICE_PROVIDER_400_UPDATION_ERROR = (
        "An error occurred while updating the Service provider account."
    )
    SERVICE_PROVIDER_400_PARTIAL_UPDATION_ERROR = (
        "An error occurred while partially updating the Service provider account."
    )
    SERVICE_PROVIDER_201_CREATION = (
        "Service provider account has been successfully created."
    )
    SERVICE_PROVIDER_201_CREATION_AND_AUTH_LINK = "Service provider account created successfully. Authentication link has been sent."
    SERVICE_PROVIDER_200_UPDATION = (
        "Service provider account has been successfully updated."
    )
    SERVICE_PROVIDER_200_UPDATION_PARTIALLY = (
        "Service provider account has been successfully partially updated."
    )
    SERVICE_PROVIDER_400_UNSUPPORTED_DEVICE = "Unsupported Device."
    SERVICE_PROVIDER_400_VERIFYING_LINK = (
        "Error occurred while verifying the authentication link."
    )
