from enum import StrEnum


class JobCategoryType(StrEnum):
    """
    Enum for delivery mode.
    """

    SERVICE = "Services"
    ADDITIONAL_SERVICE = "Additional Service"


JOB_CATEGORY_TYPE_CHOICES = [(mode.value, mode.value) for mode in JobCategoryType]
