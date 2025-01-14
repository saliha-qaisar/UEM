from enum import StrEnum


class GenderType(StrEnum):
    MALE = "Male"
    FEMALE = "Female"
    OTHERS = "Others"


GENDER_TYPE_CHOICES = [(type.value, type.value) for type in GenderType]
