from enum import StrEnum


class DisputeResponse(StrEnum):
    """
    Dispute response to be used in the `details` field of the
    `Response` object returned by the API.
    """

    DISPUTE_201_CREATION = "Dispute created successfully."


class CategoryResponse(StrEnum):
    """
    Category response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    CATEGORY_201_CREATION = "Category created successfully."
    CATEGORY_200_UPDATION = "Category Updated successfully."
    CATEGORY_204_DELETION = "Category deleted Successfully."
    CATEGORY_400_JOB_CATEGORY_ID = "job_category_id is required."
    CATEGORY_404_NOT_FOUND = "Category not found."
    CATEGORY_JOB_TYPE_204_DELETION = "Job Type deleted Successfully."
    CATEGORY_SUB_CATEGORY_TYPE_204_DELETION = "Sub Category deleted Successfully."
    CATEGORY_201_STATUS_UPDATED = "Category status Toggled successfully."
    CATEGORY_SUB_CATEGORY_201_STATUS_UPDATED = (
        "Sub Category status Toggled successfully."
    )
    CATEGORY_SUB_CATEGORY_TYPE_201_STATUS_UPDATED = (
        "Segregation Type status Toggled successfully."
    )
