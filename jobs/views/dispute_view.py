from django.db import transaction

from rest_framework import viewsets
from rest_framework import status
from rest_framework import filters
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from jobs.models import Dispute
from jobs.serializers import DisputeSerializer
from jobs.enums import (
    DisputeReason,
    DisputeResponse,
)
from jobs.utils import (
    get_disputes_against_job_category,
    get_client_disputes,
    validate_request_keys,
)
from jobs.permissions import IsCoordinator

from users.utils import format_serializer_errors, clean_error_message
from users.authentications import UserLoggedInAuthentication


class DisputeViewSet(viewsets.ModelViewSet):
    queryset = Dispute.objects.all()
    serializer_class = DisputeSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['id', 'job__segregation_type__category__parent_category__name']
    ordering_fields = ['job__segregation_type__category__parent_category__name', 'id']
    ordering = ['job__segregation_type__category__parent_category__name', 'id']

    def create(self, request, *args, **kwargs):
        data = request.data.copy()

        reason = data.get('reason')
        if reason == DisputeReason.OTHER.value:
            if not data.get('other_reason', '').strip():
                raise ValidationError(
                    "You must provide details if selected reason is Other."
                )
        else:
            if data.get('other_reason', None):
                data.pop('other_reason')

        if data.get('status', None):
            data.pop('status')

        if data.get('coordinator_remarks', None):
            data.pop('coordinator_remarks')

        serializer = self.get_serializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    "details": DisputeResponse.DISPUTE_201_CREATION.value,
                    "data": serializer.data,
                },
                status=status.HTTP_201_CREATED,
            )
        else:
            raise ValidationError(format_serializer_errors(serializer=serializer))

    # @action(detail=False, methods=["get"], url_path="get-disputes-against-job-category")
    # def get_disputes_against_job_category(self, request, *args, **kwargs):
    #     try:
    #         job_category_id = request.query_params.get('job_category_id')
    #         disputes = get_disputes_against_job_category(job_category_id=job_category_id)
    #         serializer = self.serializer_class(disputes, many=True)
    #         return Response(
    #             {"data": serializer.data},
    #             status=status.HTTP_200_OK,
    #         )
    #     except Exception as e:
    #         err_message = clean_error_message(str(e))
    #         return Response(
    #             {"error": err_message},
    #             status=status.HTTP_400_BAD_REQUEST,
    #             )

    # @action(detail=False, methods=["get"], url_path="get-client-disputes")
    # def get_client_disputes(self, request, *args, **kwargs):
    #     try:
    #         client_id = request.query_params.get("client_id")
    #         disputes = get_client_disputes(client_id=client_id)
    #         serializer = self.get_serializer(disputes, many=True)
    #         return Response(
    #             {"data": serializer.data},
    #             status=status.HTTP_200_OK,
    #         )
    #     except Exception as e:
    #         err_message = clean_error_message(str(e))
    #         return Response(
    #             {"error": err_message},
    #             status=status.HTTP_400_BAD_REQUEST,
    #         )

    @action(
        detail=True,
        methods=['patch'],
        url_path='update-status',
        permission_classes=[IsAuthenticated, IsCoordinator],
    )
    def update_status(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            validate_request_keys(request_data=request.data, required_keys=['status'])

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(
                        instance, data=request.data, partial=True
                    )
                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": DisputeResponse.DISPUTE_200_STATUS_UPDATION.value,
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(
                            format_serializer_errors(serializer=serializer)
                        )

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
                    "error": f'{DisputeResponse.DISPUTE_400_STATUS_UPDATION_ERROR} {err_message}'
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
