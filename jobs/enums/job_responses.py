from enum import StrEnum


class JobResponse(StrEnum):
    """
    Job response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    JOB_400_CREATION_ERROR = (
        "An error occurred while creating the job."
    )
    JOB_400_UPDATION_ERROR = (
        "An error occurred while updating the job."
    )
    JOB_400_PARTIAL_UPDATION_ERROR = (
        "An error occurred while partially updating the job."
    )
    JOB_400_INVALID_SLOTS = (
        "No valid slots found within the given range or insufficient employees available."
    )
    JOB_201_CREATION = "Job created successfully."
    JOB_200_UPDATION = (
        "Job has been successfully updated."
    )
    JOB_200_UPDATION_PARTIALLY = (
        "Job has been successfully partially updated."
    )
