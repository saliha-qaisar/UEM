from enum import StrEnum


class VendorResponse(StrEnum):
    """
    Vendor response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    VENDOR_201_CREATION = "Vendor account created successfully."
