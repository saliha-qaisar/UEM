from enum import StrEnum


class ClientResponse(StrEnum):
    """
    Client Response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    CLIENT_400_CREATION_ERROR = "An error occurred while creating the client account"
