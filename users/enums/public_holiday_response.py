from enum import StrEnum


class PublicHolidayResponse(StrEnum):
    """
    Public Holiday  response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    PUBLIC_HOLIDAYS_201_CREATION = "Public Holiday created successfully."
    PUBLIC_HOLIDAYS_400_CREATION_ERROR = (
        "An error occurred while creating the Public Holiday."
    )
    PUBLIC_HOLIDAYS_400_START_DATE_GREATER_END_DATE = (
        "Start date cannot be greater than end date"
    )
    PUBLIC_HOLIDAYS_400_DATE_OVERLAP = (
        "The provided date range overlaps with an existing public holiday"
    )
    PUBLIC_HOLIDAYS_400_UPDATION_ERROR = (
        "An error occurred while updating the Public Holiday"
    )
    PUBLIC_HOLIDAYS_200_UPDATION = "Public Holiday updated successfully."
    PUBLIC_HOLIDAYS_400_DISABLED_ERROR = (
        "Partial update can only be used to update the status field."
    )
