from enum import StrEnum


class MediaType(StrEnum):
    CLIENT_FEEDBACK = "Client Feedback"
    WORKER_BEFORE_JOB = "Worker Before Job"
    WORKER_AFTER_JOB = "Worker After Job"
    CLIENT_ATTACHMENT = "Client Attachment"
    DEFAULT = "Default"
    PASSPORT = "Worker Passport"
    IQAMA = "Worker Iqama"
    DISPUTE = "Dispute"


MEDIA_TYPE_CHOICES = [(type.value, type.value) for type in MediaType]
