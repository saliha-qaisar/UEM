from django.db import transaction
from rest_framework import viewsets
from rest_framework import status
from rest_framework import filters
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from inventories.enums import InventoryRequestStatus
from users.utils import format_serializer_errors, clean_error_message
from users.authentications import UserLoggedInAuthentication

from jobs.models import Dispute
from jobs.serializers import DisputeSerializer
from jobs.enums import (
    DisputeReason,
    DisputeResponse,
    JobStatus,
    AddsOnStatus,
    DisputeStatus,
)
from jobs.utils import (
    validate_request_keys,
    get_job_or_404,
)
from jobs.permissions import IsCoordinator


class DisputeViewSet(viewsets.ModelViewSet):
    queryset = Dispute.objects.all()
    serializer_class = DisputeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    search_fields = [
        'id',
        'job__segregation_type__category__parent_category__name',
    ]
    ordering_fields = [
        'job__segregation_type__category__parent_category__name',
        'id',
    ]
    ordering = [
        'job__segregation_type__category__parent_category__name',
        'id',
    ]

    def validate(self, data):
        job = get_job_or_404(data['job'])

        if not job.status in [JobStatus.COMPLETED.value, JobStatus.CANCELLED.value]:
            raise ValidationError(
                "Dispute can only be raised against a Job that is Completed or Cancelled."
            )

        job_adds_on_request_id = data.get('job_adds_on_request', None)
        if job_adds_on_request_id:
            if not job.add_on_services.filter(
                id=job_adds_on_request_id,
                status__in=[AddsOnStatus.PAID.value],
            ).exists():
                raise ValidationError(
                    "Job adds on request must belong to the job and be paid."
                )

        inventory_request_id = data.get('inventory_request', None)
        if inventory_request_id:
            if not job.inventory_requests.filter(
                id=inventory_request_id,
                status__in=[
                    InventoryRequestStatus.ASSIGNED_WORKER.value,
                    InventoryRequestStatus.RETURNED.value,
                ],
            ).exists():
                raise ValidationError(
                    "Inventory request must belong to the job and be assigned to a worker or returned."
                )

        reason = data.get('reason')
        if reason == DisputeReason.OTHER.value:
            if not data.get('other_reason', None):
                raise ValidationError(
                    "Dispute with reason 'Other' must include additional details."
                )

    def create(self, request, *args, **kwargs):
        try:
            validate_request_keys(
                request_data=request.data,
                required_keys=['job', 'reason'],
                optional_keys=[
                    'other_reason',
                    'job_adds_on_request',
                    'inventory_request',
                ],
            )

            self.validate(request.data)

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(data=request.data)
                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": DisputeResponse.DISPUTE_201_CREATION.value,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f'{DisputeResponse.DISPUTE_400_CREATION_ERROR.value} {err_message}'
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f'{DisputeResponse.DISPUTE_400_CREATION_ERROR.value} {err_message}'
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            dispute = self.get_object()
            validate_request_keys(
                request_data=request.data,
                required_keys=['status'],
                optional_keys=['coordinator_remarks'],
            )
            user = request.user
            request_data = request.data.copy()

            dispute_status = request_data['status']
            if dispute_status == DisputeStatus.RESOLVED.value:
                if not dispute.resolved_by:
                    request_data['resolved_by'] = user

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(
                        dispute, data=request_data, partial=True
                    )
                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": DisputeResponse.DISPUTE_200_STATUS_UPDATION,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f'{DisputeResponse.DISPUTE_400_STATUS_UPDATION_ERROR.value} {err_message}'
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f'{DisputeResponse.DISPUTE_400_STATUS_UPDATION_ERROR.value} {err_message}'
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
