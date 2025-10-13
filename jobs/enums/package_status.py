from enum import StrEnum


class PackageStatus(StrEnum):
    DRAFT = "Draft"
    PUBLISHED = "Published"
    ACTIVE = "Active"
    INACTIVE = "Inactive"


PACKAGE_STATUS_CHOICES = [(type.value, type.value) for type in PackageStatus]
