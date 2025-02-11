from enum import StrEnum


class EmployeeResponse(StrEnum):
    """
    Employee response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    EMPLOYEE_400_CREATION_ERROR = (
        "An error occurred while creating the employee account"
    )
    EMPLOYEE_400_UPDATION_ERROR = (
        "An error occurred while updating the employee account."
    )
    EMPLOYEE_201_CREATION = "Employee account has been successfully created."
    EMPLOYEE_201_CREATION_AND_AUTH_LINK = (
        "Employee account created successfully. Authentication link has been sent."
    )
    EMPLOYEE_200_UPDATION = "Employee account has been successfully updated."
