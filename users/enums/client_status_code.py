from enum import StrEnum


class ClientStatusCodes(StrEnum):
    """
    Client status codes messagesto be used in the `detail` field of the
    `Response` object returned by the API.
    """

    CLIENT_204_NO_CONTENT = "Client deleted successfully."
    CLIENT_400_BAD_REQUEST = "The request was invalid or cannot be otherwise served."
    CLIENT_401_UNAUTHORIZED = "Authentication credentials were missing or incorrect."
    CLIENT_403_FORBIDDEN = "You do not have permission to access this resource."
    CLIENT_404_NOT_FOUND = "Client does not exist"
    CLIENT_405_METHOD_NOT_ALLOWED = (
        "The HTTP method used is not allowed for this resource."
    )
    CLIENT_500_INTERNAL_SERVER_ERROR = (
        "An internal server error occurred. Please try again later."
    )
