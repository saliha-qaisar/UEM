from enum import StrEnum


class FixPackageType(StrEnum):
    CUSTOM = "custom"
    PRE_DEFINED = "Pre defined"


FIX_PACKAGE_TYPE_CHOICES = [(type.value, type.value) for type in FixPackageType]
