from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError
from rest_framework import status, filters, viewsets
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

from jobs.permissions import IsFinanceManager, IsSuperAdmin
from jobs.constants import REFUND_REQUIRED_KEYS, REFUND_OPTIONAL_KEYS, REFUND_ITEM_KEYS
from jobs.filter_sets import RefundFilter
from jobs.utils import upload_media
from jobs.enums import (
    JobStatus,
    RefundReason,
    RefundItemType,
    RefundStatus,
    RefundResponse,
    MediaType,
    RefundPaymentStatus,
)
from jobs.utils import (
    validate_request_keys,
    get_job_or_404,
    parse_nested_querydict,
)
from jobs.serializers import (
    RefundSerializer,
    RefundItemSerializer,
    RefundItemInstanceSerializer,
)
from jobs.models import Refund, RefundItem, RefundItemInstance, JobAddsOnRequest


from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.enums import UserTypes, GeneralActions
from users.utils import (
    get_user_from_token,
    format_serializer_errors,
    clean_error_message,
)
from users.pagination import CustomPagination
from users.authentications import UserLoggedInAuthentication

from inventories.models import InventoryRequest, ItemAssignment


@require_module_access(Modules.REFUND)
class RefundViewSet(viewsets.ModelViewSet):
    queryset = Refund.objects.all()
    serializer_class = RefundSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [
        filters.SearchFilter,
        DjangoFilterBackend,
    ]
    filterset_class = RefundFilter
    search_fields = [
        "id",
        "job__id",
        "job__client__first_name",
        "job__client__last_name",
    ]
    pagination_class = CustomPagination

    def get_permissions(self):
        action = self.action

        if action in [
            GeneralActions.CREATE,
        ]:
            return [IsAuthenticated(), IsSuperAdmin()]

        elif action in [GeneralActions.PARTIAL_UPDATE, GeneralActions.UPDATE]:
            return [IsAuthenticated(), IsFinanceManager()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            # import pdb; pdb.set_trace()
            request_data = request.POST.copy()

            data = parse_nested_querydict(request_data)
            # validate_refund_payload_structure(data)
            validate_request_keys(
                request_data=data,
                required_keys=REFUND_REQUIRED_KEYS,
                optional_keys=REFUND_OPTIONAL_KEYS,
            )

            job = get_job_or_404(data["job"])
            if job.status not in [
                JobStatus.COMPLETED.value,
                JobStatus.CANCELLED.value,
                JobStatus.DISPUTED.value,
            ]:
                raise Exception(
                    "Refund can only be created against a Job that is Completed, Disputed, or Cancelled."
                )

            reason = data["reason"]
            description = data.get("description", None)
            if reason == RefundReason.OTHER.value:
                if not description or not description.strip():
                    raise Exception(
                        "You must provide description if the selected refund reason is Other."
                    )

            if not any(data.get(key) for key in REFUND_ITEM_KEYS):
                raise Exception(
                    "To initiate a refund please include atleast one job item: service, additional_services, "
                    "additional_hours, or inventories."
                )

            with transaction.atomic():
                try:
                    # import pdb; pdb.set_trace()

                    refund_data = {
                        "job": int(data["job"]),
                        "reason": reason,
                        "description": description,
                        "type": data["type"],
                    }

                    serializer = self.get_serializer(
                        data=refund_data, context=self.get_serializer_context()
                    )

                    if serializer.is_valid():
                        refund = serializer.save()
                    else:
                        raise ValidationError(
                            format_serializer_errors(serializer=serializer)
                        )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{RefundResponse.REFUND_400_CREATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                # import pdb; pdb.set_trace()
                try:
                    service = data.get("service", None)
                    if service:
                        if RefundItem.objects.filter(job=job).exists():
                            raise Exception(
                                "Refund against this service has already been initiated."
                            )
                        service_data = {
                            "job": job.id,
                            "charge_id": service["charge_id"],
                            "original_amount": service["original_amount"],
                            "refund_amount": service["refund_amount"],
                            "type": RefundItemType.SERVICE.value,
                            "refund": refund.id,
                        }
                        serializer = RefundItemSerializer(data=service_data)
                        if serializer.is_valid():
                            serializer.save()
                            job.refund_status = (
                                RefundPaymentStatus.REFUND_INITIATED.value
                            )
                            job.save(update_fields=["refund_status"])
                        else:
                            raise ValidationError(
                                format_serializer_errors(serializer=serializer)
                            )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{RefundResponse.REFUND_400_SERVICE_CREATION_ERROR.value} {err_message}",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                try:
                    additional_hours = data.get("additional_hours", None)
                    if additional_hours:
                        job_adds_on_request_id = additional_hours["job_adds_on_request"]
                        job_adds_on_request = JobAddsOnRequest.objects.get(
                            id=job_adds_on_request_id
                        )
                        if RefundItem.objects.filter(
                            job_adds_on_request=job_adds_on_request
                        ).exists():
                            raise ValidationError(
                                "Refund against this additional_hours has already been initiated."
                            )
                        additional_hours_data = {
                            "job_adds_on_request": additional_hours[
                                "job_adds_on_request"
                            ],
                            "charge_id": additional_hours["charge_id"],
                            "original_amount": additional_hours["original_amount"],
                            "refund_amount": additional_hours["refund_amount"],
                            "type": RefundItemType.ADDITIONAL_HOURS.value,
                            "refund": refund.id,
                        }
                        serializer = RefundItemSerializer(data=additional_hours_data)
                        if serializer.is_valid():
                            serializer.save()
                            job_adds_on_request.refund_status = (
                                RefundPaymentStatus.REFUND_INITIATED.value
                            )
                            job_adds_on_request.save(update_fields=["refund_status"])
                        else:
                            raise ValidationError(
                                format_serializer_errors(serializer=serializer)
                            )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{RefundResponse.REFUND_400_ADDITIONAL_HOURS_CREATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                try:
                    additional_services = data.get("additional_services", None)
                    if additional_services:
                        job_adds_on_request_id = additional_services[
                            "job_adds_on_request"
                        ]
                        job_adds_on_request = JobAddsOnRequest.objects.get(
                            id=job_adds_on_request_id
                        )
                        if RefundItem.objects.filter(
                            job_adds_on_request=job_adds_on_request
                        ).exists():
                            raise ValidationError(
                                "Refund against this additonal_services has already been initiated."
                            )

                        additional_services_data = {
                            "job_adds_on_request": additional_services[
                                "job_adds_on_request"
                            ],
                            "charge_id": additional_services["charge_id"],
                            "original_amount": additional_services["original_amount"],
                            "refund_amount": additional_services["refund_amount"],
                            "type": RefundItemType.ADDITIONAL_SERVICE.value,
                            "refund": refund.id,
                        }
                        serializer = RefundItemSerializer(data=additional_services_data)
                        if serializer.is_valid():
                            serializer.save()
                            job_adds_on_request.refund_status = (
                                RefundPaymentStatus.REFUND_INITIATED.value
                            )
                            job_adds_on_request.save(update_fields=["refund_status"])
                        else:
                            raise ValidationError(
                                format_serializer_errors(serializer=serializer)
                            )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{RefundResponse.REFUND_400_ADDITIONAL_SERVICES_CREATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                try:
                    inventories = data.get("inventories", None)
                    if inventories:
                        for item in inventories:
                            item_assignment_id = item["item_assignment"]
                            item_assignment = ItemAssignment.objects.get(
                                id=item_assignment_id
                            )
                            if RefundItemInstance.objects.filter(
                                item_assignment=item_assignment
                            ).exists():
                                raise Exception(
                                    "Refund against this inventory item has already been initiated."
                                )
                            ir = item["inventory_request"]
                            inventory_request = InventoryRequest.objects.get(id=ir)
                            charge_id = item["charge_id"]
                            ir_ri, created = RefundItem.objects.get_or_create(
                                inventory_request=inventory_request,
                                refund=refund,
                                charge_id=charge_id,
                                type=RefundItemType.INVENTORY.value,
                                defaults={
                                    "original_amount": 0.0,
                                    "refund_amount": 0.0,
                                },
                            )
                            item_data = {
                                "refund_item": ir_ri.id,
                                "item_assignment": item["item_assignment"],
                                "charge_id": item["charge_id"],
                                "original_amount": item["original_amount"],
                                "refund_amount": item["refund_amount"],
                                "barcode": item["barcode"],
                            }
                            serializer = RefundItemInstanceSerializer(data=item_data)
                            if serializer.is_valid():
                                serializer.save()
                                item_assignment.refund_status = (
                                    RefundPaymentStatus.REFUND_INITIATED.value
                                )
                                item_assignment.save(update_fields=["refund_status"])
                            else:
                                raise ValidationError(
                                    format_serializer_errors(serializer=serializer)
                                )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{RefundResponse.REFUND_400_INVENTORY_CREATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                refund_serializer = self.get_serializer(refund)
                return Response(
                    {
                        "details": RefundResponse.REFUND_201_CREATION.value,
                        "data": refund_serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{RefundResponse.REFUND_400_CREATION_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        """
        Update refund items with media proofs and process the refund.
        """

        try:
            refund = self.get_object()

            if refund.status not in [
                RefundStatus.IN_PROGRESS.value,
                RefundStatus.FAILED.value,
            ]:
                raise Exception(
                    "You can only process the refunds that are in progress or failed."
                )

            user = get_user_from_token(request)
            request_data = request.POST.copy()
            data = parse_nested_querydict(request_data)

            validate_request_keys(
                request_data=data,
                required_keys=["items"],
            )
            # import pdb; pdb.set_trace()
            try:
                items = data.get("items")
                id_media_map = {}
                for item in items:
                    item_id = int(item.get("id"))
                    media_urls = item.get("media_urls")
                    if len(media_urls) > 3:
                        raise Exception()
                    id_media_map[item_id] = media_urls
            except Exception as e:
                refund.status = RefundStatus.FAILED.value
                refund.save_with_user(user)
                raise Exception(RefundResponse.REFUND_400_INVALID_PROOF_PAYLOAD.value)

            with transaction.atomic():
                try:
                    for refund_item in refund.items.all():
                        try:
                            media_urls = id_media_map[refund_item.id]
                        except Exception as e:
                            raise Exception(
                                f"Please upload proof for all refund items."
                            )

                        upload_media(
                            media_urls=media_urls,
                            object=refund_item,
                            user=user,
                            media_type=MediaType.DEFAULT.value,
                        )

                        if (
                            refund_item.type == RefundItemType.SERVICE.value
                            and refund_item.job
                        ):
                            refund_item.job.refund_status = (
                                RefundPaymentStatus.REFUNDED.value
                            )
                            refund_item.job.save(update_fields=["refund_status"])

                        elif (
                            refund_item.type
                            in [
                                RefundItemType.ADDITIONAL_HOURS.value,
                                RefundItemType.ADDITIONAL_SERVICE.value,
                            ]
                            and refund_item.job_adds_on_request
                        ):
                            refund_item.job_adds_on_request.refund_status = (
                                RefundPaymentStatus.REFUNDED.value
                            )
                            refund_item.job_adds_on_request.save(
                                update_fields=["refund_status"]
                            )

                        elif (
                            refund_item.type == RefundItemType.INVENTORY.value
                            and refund_item.inventory_request
                        ):
                            for instance in refund_item.instances.all():
                                instance.item_assignment.refund_status = (
                                    RefundPaymentStatus.REFUNDED.value
                                )
                                instance.item_assignment.save(
                                    update_fields=["refund_status"]
                                )

                    refund.status = RefundStatus.PROCESSED.value
                    refund.save_with_user(user)
                    return Response(
                        {
                            "details": RefundResponse.REFUND_200_PROCESSING.value,
                            "data": self.get_serializer(refund).data,
                        },
                        status=status.HTTP_200_OK,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))

            refund.status = RefundStatus.FAILED.value
            refund.save_with_user(user)
            return Response(
                {
                    "error": f"{RefundResponse.REFUND_400_PROCESSING_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{RefundResponse.REFUND_400_PROCESSING_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())

            user = get_user_from_token(request)

            if user._get_user_type() == UserTypes.FINANCE_MANAGER.value:
                print(user._get_user_type())
                queryset = queryset.filter(
                    status__in=[
                        RefundStatus.IN_PROGRESS.value,
                        RefundStatus.FAILED.value,
                        RefundStatus.PROCESSED.value,
                    ]
                )

            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return Response(
                {"data": serializer.data},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{RefundResponse.REFUND_400_LIST_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def retrieve(self, request, *args, **kwargs):
        """
        Method to retrieve a single refund by ID with role-based permission validation.

        Finance Managers can only access refunds with IN_PROGRESS, FAILED, or PROCESSED status.
        Super Admins can access any refund without status restrictions.

        """
        try:

            instance = self.get_object()
            user = get_user_from_token(request)

            if user._get_user_type() == UserTypes.FINANCE_MANAGER.value:
                if instance.status not in [
                    RefundStatus.IN_PROGRESS.value,
                    RefundStatus.FAILED.value,
                    RefundStatus.PROCESSED.value,
                ]:
                    raise Exception(
                        "You do not have the permission to retrieve this refund"
                    )

            serializer = self.get_serializer(instance)
            return Response(
                {"data": serializer.data},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{RefundResponse.REFUND_400_RETRIEVE_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-status",
    )
    def update_status(self, request, *args, **kwargs):
        """
        Custom action method to update refund status with role-based permission validation.

        Permission rules:
        - Finance Managers: Cannot set to PENDING, IN_PROGRESS, NOT_APPLICABLE, or PROCESSED
                            Can only set to FAILED if current status is IN_PROGRESS

        - Super Admins:     Cannot modify PROCESSED/FAILED refunds
                            Cannot set status to PROCESSED/FAILED

        """
        try:
            user = get_user_from_token(request)
            refund = self.get_object()

            validate_request_keys(
                request_data=request.data,
                required_keys=["status"],
            )

            user_type = user._get_user_type()
            refund_status = request.data["status"]

            if user_type == UserTypes.FINANCE_MANAGER.value:
                if refund_status in [
                    RefundStatus.PENDING.value,
                    RefundStatus.IN_PROGRESS.value,
                    RefundStatus.NOT_APPLICABLE.value,
                ]:
                    raise Exception(
                        "You do not have the permission to change the refund status to pending, in progress, or not applicable."
                    )

                if refund_status == RefundStatus.PROCESSED.value:
                    raise Exception(
                        "You cannot change the refund status to processed without providing proofs."
                    )

                if (
                    refund_status == RefundStatus.FAILED.value
                    and refund.status
                    not in [
                        RefundStatus.IN_PROGRESS.value,
                    ]
                ):
                    raise Exception(
                        "You cannot change the refund status to failed if its not in progress."
                    )

            else:
                if refund.status in [
                    RefundStatus.PROCESSED.value,
                    RefundStatus.FAILED.value,
                ]:
                    raise Exception(
                        "You do not have the permission to change the refund status if its being processed or failed."
                    )

                if refund_status in [
                    RefundStatus.PROCESSED.value,
                    RefundStatus.FAILED.value,
                ]:
                    raise Exception(
                        "You do not have the permission to change the refund status to processed or failed."
                    )

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(
                        refund, data=request.data, partial=True
                    )

                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": RefundResponse.REFUND_200_STATUS_UPDATION.value,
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
                            "error": f"{RefundResponse.REFUND_400_STATUS_UPDATION_ERROR.value} {err_message}."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{RefundResponse.REFUND_400_STATUS_UPDATION_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
