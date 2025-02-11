from enum import StrEnum


class HistoryType(StrEnum):
    """
    Enum for history types.
    """

    REPORTING_TO = "reporting_to"
    DESIGNATION = "designation"
    EFFECTIVE_DATE = "effective_date"
