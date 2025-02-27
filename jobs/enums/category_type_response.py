from enum import StrEnum


class CategoryTypeResponse(StrEnum):
    """
    Category Type response to be used in the `detail` field of the
    `Response` object returned by the API.
    """

    CATEGORY_TYPE_400_PARENT_ID = "parent_id is required."
    CATEGORY_TYPE_400_PARENT_CATEGORY = "Parent Category not found."
    CATEGORY_TYPE_400_CHILD_ID = "child_id is required."
    CATEGORY_TYPE_400_CHILD_CATEGORY = "Child Category not found."
