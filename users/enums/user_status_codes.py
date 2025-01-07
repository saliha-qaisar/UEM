from enum import StrEnum


class UserStatusCodes(StrEnum):
    """
    User status codes messagesto be used in the `detail` field of the
    `Response` object returned by the API.
    """

    USER_204_NO_CONTENT = "User deleted successfully."
    USER_205_RESET_CONTENT = "Successfully logged out."
    USER_400_BAD_REQUEST = "The request was invalid or cannot be otherwise served."
    USER_401_UNAUTHORIZED = "Authentication credentials were missing or incorrect."
    USER_403_FORBIDDEN = "You do not have permission to access this resource."
    USER_404_NOT_FOUND = "The requested resource could not be found."
    USER_405_METHOD_NOT_ALLOWED = (
        "The HTTP method used is not allowed for this resource."
    )
    USER_500_INTERNAL_SERVER_ERROR = (
        "An internal server error occurred. Please try again later."
    )
