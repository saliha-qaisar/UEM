from enum import StrEnum


class ShiftResponse(StrEnum):
    """
    Shift response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    SHIFT_400_VALID_FORMAT = "Please Provide date in valid format. Use YYYY-MM-DD."
