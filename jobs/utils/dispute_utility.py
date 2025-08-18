from jobs.models import Dispute
from jobs.enums import DisputeStatus


def get_disputes_against_job_category(job_category_id, active=False):
    queryset = Dispute.objects.filter(
        job__segregation_type__category__parent_category__id=job_category_id
    )

    if active:
        queryset = queryset.exclude(status=DisputeStatus.RESOLVED.value)

    return queryset


def get_client_disputes(client_id, active=False):
    queryset = Dispute.objects.filter(job__client__id=client_id)

    if active:
        queryset = queryset.exclude(status=DisputeStatus.RESOLVED.value)

    return queryset
