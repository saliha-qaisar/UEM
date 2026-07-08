from enum import StrEnum


class UserResponse(StrEnum):
    """
    User response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    USER_204_NO_CONTENT = "User blocked successfully."
    USER_200_UNBLOCK = "User unblocked successfully."
    USER_205_USER_LOGGED_OUT = "Successfully logged out."
    USER_201_OTP_ACCOUNT_VERIFICATION = (
        "OTP is sent successfully for account varification."
    )
    USER_200_RESET_PASSWORD_LINK_SENT = (
        "Password reset link sent successfully. Please check your email."
    )
    USER_200_SEND_AUTH_LINK = "Authentication link has been sent."
    USER_200_LOGIN_SUCCESSFUL = "Login successful."
    USER_200_OTP_VERIFIED = "OTP verified successfully."
    USER_200_OTP_SENT = "OTP sent successfully."
    USER_200_EXISTING_OTP = "OTP is still valid. Please use the existing OTP."
    USER_401_INVALID_TOKEN = "Invalid or expired token."
    USER_401_INVALID_OTP = "Invalid OTP."
    USER_400_LOGIN_ERROR = "An error occurred during login."
    USER_400_AUTH_LINK_ERROR = "An error occurred while sending auth link."

    USER_400_BAD_REQUEST = "Invalid email or password. Please try again."
    USER_401_UNAUTHORIZED = "Authentication credentials were missing or incorrect."
    USER_403_FORBIDDEN = "You do not have permission to access this resource."
    USER_404_NOT_FOUND = "The requested resource could not be found."
    USER_405_METHOD_NOT_ALLOWED = (
        "The HTTP method used is not allowed for this resource."
    )
    USER_400_BLOCKED = "Your account is blocked. Please contact Admin."
    USER_429_TOO_MANY_REQUESTS = (
        "Too many reset attempts. Please try again after 15 minutes."
    )
    USER_500_INTERNAL_SERVER_ERROR = (
        "An internal server error occurred. Please try again later."
    )
    USER_200_OK = "OK."
    USER_403_OTP_ATTEMPTS = (
        "Too many failed attempts. Please try again later or contact support."
    )
    USER_400_OTP_VERIFY = "An error occurred while verifying the OTP."
