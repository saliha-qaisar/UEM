from enum import StrEnum


class JobResponse(StrEnum):
    """
    Job response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    JOB_400_CREATION_ERROR = "An error occurred while creating the job."
    JOB_400_CREATION_ERROR_MAX_UPLOAD_REACH = "You can upload up to 3 images."
    JOB_400_UPDATION_ERROR = "An error occurred while updating the job."
    JOB_400_PARTIAL_UPDATION_ERROR = (
        "An error occurred while partially updating the job."
    )
    JOB_400_INVALID_SLOTS = "No valid slots found within the given range or insufficient employees available."
    JOB_201_CREATION = "Job created successfully."
    JOB_200_UPDATION = "Job has been successfully updated."
    JOB_200_UPDATION_PARTIALLY = "Job has been successfully partially updated."
    JOB_400_HOURS_AND_EMPLOYEES_REQUIRED = (
        "Number of hours and Number of employees are required."
    )
    JOB_400_INVALID_SCHEDULE_TIME = "Schedule time cannot be in past."
    JOB_400_INVALID_EMPLOYEES = (
        "Assigned employees cannot be greater than the number of employees."
    )
    JOB_404_NOT_FOUND = "Job of the specified ID was not found."
    JOB_400_INVALID_Complete_STATUS = (
        "You can not change job status to complete if job is not in progress."
    )
    JOB_400_INVALID_IN_PROGRESS_STATUS = (
        "Please Mark your previous job as complete first before Starting a New Job"
    )
    JOB_400_Revert_Complete_STATUS = "You cannot revert the status of a completed job to 'In Progress' if a new job has already been started."
    JOB_400_MORE_WORKERS_REQUIRED = "More workers are required to complete this add-on job. Please ask client to order a separate job."
    JOB_400_START_COMMUTE_FIRST = "Please start commute first before starting this job."
    JOB_400_INVALID_CANCEL_STATUS = (
        "You can not cancel job has already been assigned and started."
    )
    JOB_400_INVALID_EMPLOYEE_CANCEL_STATUS = (
        "You can not cancel job without providing the cancellation reason."
    )
    JOB_400_INVALID_EMPLOYEE_CANCEL_Reason = "You can not cancel job with reason `Client not present on site.` without starting the commute"
    JOB_400_INVALID_PROOF_OF_ARRIVAL = "You can not cancel job with reason `Client not present on site.` without providing proof of arrival."
    JOB_400_FEEDBACK_INVALID_STATUS = (
        "You can not provide feedback for a job that is not completed."
    )
    JOB_400_INVALID_CANCELLATION_JOB_HAS_INVENTORY = (
        "This job includes inventory. Please contact your coordinator "
    )
    JOB_400_INVALID_PROOF_OF_START = (
        "Required: Upload 1-3 photos of the job site before you can start"
    )
    JOB_400_INVALID_PROOF_OF_Completion = (
        "Required: Upload 1-3 photos of the job site before you can complete the job"
    )
    JOB_400_INVALID_ARRIVAL_STATUS = (
        "You can not start job before the assignmnet of require employees."
    )

    JOB_200_ASSIGNMENT = "Job assigned successfully."
    JOB_400_ASSIGNMENT_ERROR = "An error occurred while assigning the job."

    JOB_400_REQUEST_INVALID_JOB_STATUS = (
        "Action blocked. The job's current status does not support this action."
    )

    JOB_400_ASSIGNMENT_INVALID_WORKLOAD = (
        "Cannot assign job because you have no available workers at the moment."
    )

    JOB_400_ASSIGNMENT_INVALID = "Cannot assign job because required number of employees have already been assigned."
    JOB_400_WORKER_UNAVAILABLE = "Cannot assign job because you or your team are not available for this job's scheduled time."

    JOB_200_REJECTION = "Job rejected successfully."
    JOB_400_REJECTION_ERROR = "An error occurred while rejecting the job."

    JOB_200_RESCHEDULE_NOTIFICATION = "Client has been notified to reschedule the job."
    JOB_400_RESCHEDULE_NOTIFICATION_ERROR = (
        "Failed to notify client for job reschedule."
    )
