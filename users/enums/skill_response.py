from enum import StrEnum


class SkillResponse(StrEnum):
    """
    Skill response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    SKILL_201_CREATION = "Skill created successfully."
    SKILL_400_CREATION_ERROR = "An error occurred while creating the skill."
    SKILL_204_DELETION = "Skill deleted successfully."
    SKILL_400_EMPLOYEE_ASSOCIATION = (
        "Employee are associated with this Skill Set. Please remove all Employee first."
    )
    SKILL_200_UPDATION = "Skill updated successfully."
    SKILL_400_UPDATION_ERROR = "An error occurred while updating the skill."
    SKILL_200_PARTIAL_UPDATION = "Skill was partially updated."
    SKILL_400_PARTIAL_UPDATION = "An error occurred while partially updating the skill."
