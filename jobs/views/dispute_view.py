from django.db import transaction
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework import viewsets
from rest_framework import status
from rest_framework import filters
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from inventories.enums import InventoryRequestStatus
from inventories.models import InventoryRequest

from users.utils import format_serializer_errors, clean_error_message
from users.enums import GeneralActions, UserTypes
from users.authentications import UserLoggedInAuthentication
from users.permissions import IsAdminOrSuperAdmin

from notifications.utils import (
    push_notification_to_coordinators,
    push_notification_to_user,
    push_real_time_notification_to_user,
)

from jobs.filter_sets import DisputeFilter
from jobs.models import Dispute, JobAddsOnRequest
from jobs.serializers import DisputeSerializer
from jobs.enums import (
    DisputeReason,
    DisputeResponse,
    JobStatus,
    DisputeStatus,
    MediaType,
)

from jobs.utils import (
    validate_request_keys,
    get_job_or_404,
)
from jobs.permissions import CanFetchDispute, CanCreateDispute
from jobs.utils import upload_media
from users.utils import get_user_from_token
from users.pagination import CustomPagination


class DisputeViewSet(viewsets.ModelViewSet):
    queryset = Dispute.objects.all()
    serializer_class = DisputeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [
        filters.SearchFilter,
        DjangoFilterBackend,
    ]
    filterset_class = DisputeFilter
    search_fields = [
        'id',
        'job__segregation_type__category__parent_category__name',
    ]

    pagination_class = CustomPagination

    def get_permissions(self):
        action = self.action

        if action in [
            GeneralActions.CREATE,
        ]:
            return [IsAuthenticated(), CanCreateDispute()]
        elif action in [
            GeneralActions.List,
            GeneralActions.Retrieve,
        ]:
            return [IsAuthenticated(), CanFetchDispute()]
        elif action in [GeneralActions.PARTIAL_UPDATE, GeneralActions.UPDATE]:
            return [IsAuthenticated(), IsAdminOrSuperAdmin()]

        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()

        user = self.request.user
        if user._get_user_type() in [
            UserTypes.CLIENT,
        ]:
            return qs.filter(job__client=user)

        return qs

    def validate(self, data):
        job = get_job_or_404(data['job'])

        if job.status not in [
            JobStatus.COMPLETED.value,
            JobStatus.CANCELLED.value,
        ]:
            raise Exception(
                "Dispute can only be raised against a Service that is Completed or Cancelled."
            )

        reason = data.get('reason')
        job_adds_on_request_id = data.get('job_adds_on_request', None)
        inventory_request_id = data.get('inventory_request', None)

        if reason == DisputeReason.ADD_ONS.value and not job_adds_on_request_id:
            raise Exception(
                "You must provide a add_ons request if the selected dispute reason is Add_ons."
            )

        if reason == DisputeReason.INVENTORY.value and not inventory_request_id:
            raise Exception(
                "You must provide an inventory request if the selected dispute reason is Inventory."
            )

        if job_adds_on_request_id:
            job_adds_on_request = get_object_or_404(
                JobAddsOnRequest, id=job_adds_on_request_id
            )

        if inventory_request_id:
            inventory_request = get_object_or_404(
                InventoryRequest, id=inventory_request_id
            )

        description = data.get('description', None)
        if reason == DisputeReason.OTHER.value:
            if not description or not description.strip():
                raise Exception(
                    "You must provide description if the selected dispute reason is Other."
                )

    def create(self, request, *args, **kwargs):
        try:
            validate_request_keys(
                request_data=request.data,
                required_keys=['job', 'reason'],
                optional_keys=[
                    'description',
                    'job_adds_on_request',
                    'inventory_request',
                    "media_urls",
                ],
            )
            media_urls = request.data.getlist("media_urls", None)
            if len(media_urls) > 3:
                raise Exception("You cannot upload more than 3 files")

            self.validate(request.data)

            request_data = request.data.copy()
            request_data.pop('media_urls', None)

            dispute_reason = request_data['reason']
            if dispute_reason != DisputeReason.ADD_ONS.value:
                if request_data.get('job_adds_on_request', None):
                    request_data.pop('job_adds_on_request')

            if dispute_reason != DisputeReason.INVENTORY.value:
                if request_data.get('inventory_request', None):
                    request_data.pop('inventory_request')

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(data=request_data)
                    if serializer.is_valid():
                        instance = serializer.save()
                        user = get_user_from_token(request=request)
                        if media_urls:
                            upload_media(
                                media_urls=media_urls,
                                object=instance,
                                user=user,
                                media_type=MediaType.DEFAULT.value,
                            )

                        job_type = (
                            instance.job.segregation_type.category.parent_category.name
                            if instance.job
                            and instance.job.segregation_type
                            and instance.job.segregation_type.category
                            and instance.job.segregation_type.category.parent_category
                            and instance.job.segregation_type.category.parent_category.name
                            else ""
                        )

                        client = instance.job.client

                        transaction.on_commit(
                            lambda: (
                                push_notification_to_coordinators(
                                    title="Dispute Raised",
                                    message=f"Dispute Id: {instance.id} Dispute has been raised regarding Job: {job_type} job.",
                                    type="DISPUTE_RAISED_REQUEST",
                                    data_id=instance.id,
                                ),
                                push_notification_to_user(
                                    user=client,
                                    title="Dispute Raised",
                                    message=f"Complaint submitted for job {instance.job.id}, {job_type}.",
                                    type="DISPUTE_RAISED_REQUEST",
                                    data_id=instance.id,
                                ),
                                push_real_time_notification_to_user(
                                    user=client,
                                    title="Dispute Raised",
                                    body=f"Complaint submitted for job {instance.job.id}, {job_type}.",
                                    type="DISPUTE_RAISED_REQUEST",
                                    data_id=instance.id,
                                ),
                            )
                        )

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
            if dispute.status == DisputeStatus.RESOLVED.value:
                raise Exception("Dispute has already been resolved.")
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
                        instance = serializer.save()

                        client = instance.job.client

                        job_type = (
                            instance.job.segregation_type.category.parent_category.name
                            if instance.job
                            and instance.job.segregation_type
                            and instance.job.segregation_type.category
                            and instance.job.segregation_type.category.parent_category
                            and instance.job.segregation_type.category.parent_category.name
                            else ""
                        )

                        if instance.status == DisputeStatus.IN_REVIEW.value:
                            transaction.on_commit(
                                lambda: (
                                    push_notification_to_user(
                                        user=client,
                                        title="Dispute Under Review",
                                        message=f"Dispute Id: {instance.id}_dispute is under review.",
                                        type="DISPUTE_UNDER_REVIEW_REQUEST",
                                        data_id=instance.id,
                                    ),
                                    push_real_time_notification_to_user(
                                        user=client,
                                        title="Dispute Under Review",
                                        body=f"Dispute Id: {instance.id}_dispute is under review.",
                                        type="DISPUTE_UNDER_REVIEW_REQUEST",
                                        data_id=instance.id,
                                    ),
                                )
                            )

                        elif instance.status == DisputeStatus.RESOLVED.value:
                            transaction.on_commit(
                                lambda: (
                                    push_notification_to_user(
                                        user=client,
                                        title="Dispute Resolved",
                                        message=f"Dispute id: {instance.id} dispute regarding {job_type} job has been resolved.",
                                        type="DISPUTE_RESOLVED_REQUEST",
                                        data_id=instance.id,
                                    ),
                                    push_real_time_notification_to_user(
                                        user=client,
                                        title="Dispute Resolved",
                                        body=f"Dispute id: {instance.id} dispute regarding {job_type} job has been resolved.",
                                        type="DISPUTE_RESOLVED_REQUEST",
                                        data_id=instance.id,
                                    ),
                                )
                            )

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
