from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q
from django.utils.dateparse import parse_date

from jobs.enums import RefundType, RefundStatus
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from jobs.models import Refund, JobAddsOnRequest, Job
from inventories.models.item_assignment import ItemAssignment, ItemAssignmentStatus
from jobs.serializers.refund_serializer import (
    RefundSerializer,
    RefundableItemSerializer,
    RefundableAddonHoursSerializer,
    RefundableAddonServicesSerializer,
    RefundListSerializer,
)
from jobs.enums import AddsOnStatus, AddsOnType

from jobs.utils.refund_utility import (
    get_refundable_unused_inventory,
    get_refundable_used_inventory,
)


class RefundViewSet(ModelViewSet):
    queryset = Refund.objects.all()
    authentication_classes = [UserLoggedInAuthentication]
    serializer_class = RefundSerializer  # Default serializer
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        """Override to use different serializers for different actions"""
        action_serializers = {
            'list_refunds': RefundListSerializer,
            'refundable_addon_hours': RefundableAddonHoursSerializer,
            'refundable_addon_services': RefundableAddonServicesSerializer,
            'used_refundable_items': RefundableItemSerializer,
        }

        return action_serializers.get(self.action, RefundSerializer)

    @action(detail=True, methods=["get"], url_path="unused-refundable-items")
    def unused_refundable_items(self, request, pk=None):
        """Get unused inventory items that can be refunded for a job"""

        job = get_object_or_404(Job, pk=pk)
        refundable_items = get_refundable_unused_inventory(job)
        serializer = RefundableItemSerializer(refundable_items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="used-refundable-items")
    def used_refundable_items(self, request, pk=None):
        """Get used inventory items that can be refunded for a job"""

        job = get_object_or_404(Job, pk=pk)
        used_items = get_refundable_used_inventory(job)
        serializer = RefundableItemSerializer(used_items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="item-refund")
    def refund_item(self, request, pk=None):
        """Refund a specific inventory item"""
        item_assignment = get_object_or_404(ItemAssignment, pk=pk)

        if Refund.objects.filter(item_assignment_id=pk).exists():
            return Response(
                {"error": "This item is already refunded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if item_assignment.status not in [
            ItemAssignmentStatus.USED.value,
            ItemAssignmentStatus.UNUSED.value,
        ]:
            return Response(
                {"error": "This item is not eligible for refund."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refund = Refund.objects.create(
            job=item_assignment.inventory_request.job,
            item_assignment=item_assignment,
            refund_type=RefundType.INVENTORY.value,
            reason=request.data.get(
                "reason",
                (
                    "Unused Inventory"
                    if item_assignment.status == ItemAssignmentStatus.UNUSED.value
                    else "Used Inventory"
                ),
            ),
            amount=item_assignment.item_instance.batch.item.get_price(),  # Changed this line
        )

        return Response(
            {"message": "Refund created successfully.", "refund_id": refund.id},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="refundable-addon-hours")
    def refundable_addon_hours(self, request, pk=None):
        """Get refundable add-on hours for a job"""
        job = get_object_or_404(Job, pk=pk)

        refundable_hours = job.add_on_services.filter(
            adds_on_type=AddsOnType.HOURS.value,
            status=AddsOnStatus.PAID.value,
            refund_additional_services__isnull=True,
        ).select_related('requested_by')

        serializer = RefundableAddonHoursSerializer(refundable_hours, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="addon-hours-refund")
    def refund_addon_hours(self, request, pk=None):
        """Refund specific add-on hours"""
        addon_hours = get_object_or_404(JobAddsOnRequest, pk=pk)

        if addon_hours.adds_on_type != AddsOnType.HOURS.value:
            return Response(
                {"error": "This is not an add-on hours request."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if addon_hours.refund_additional_services.exists():
            return Response(
                {"error": "This add-on hours is already refunded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if addon_hours.status != AddsOnStatus.PAID.value:
            return Response(
                {"error": "Only paid add-on hours can be refunded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refund = Refund.objects.create(
            job=addon_hours.job,
            adds_on_request=addon_hours,
            refund_type=RefundType.SERVICE.value,  # New refund type for hours
            reason=request.data.get("reason", "Add-on hours refund"),
            amount=addon_hours.total_price,
            status=RefundStatus.IN_PROGRESS.value,
        )

        return Response(
            {
                "message": "Add-on hours refund created successfully.",
                "refund_id": refund.id,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="refundable-addon-services")
    def refundable_addon_services(self, request, pk=None):
        """Get refundable add-on services for a job"""
        job = get_object_or_404(Job, pk=pk)

        refundable_services = job.add_on_services.filter(
            adds_on_type=AddsOnType.SERVICES.value,
            status=AddsOnStatus.PAID.value,
            refund_additional_services__isnull=True,
        ).select_related('segregation_type', 'requested_by')

        serializer = RefundableAddonServicesSerializer(refundable_services, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="addon-services-refund")
    def refund_addon_services(self, request, pk=None):
        """Refund specific add-on services"""
        addon_service = get_object_or_404(JobAddsOnRequest, pk=pk)

        if addon_service.adds_on_type != AddsOnType.SERVICES.value:
            return Response(
                {"error": "This is not an add-on services request."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if addon_service.refund_additional_services.exists():
            return Response(
                {"error": "This add-on service is already refunded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if addon_service.status != AddsOnStatus.PAID.value:
            return Response(
                {"error": "Only paid add-on services can be refunded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refund = Refund.objects.create(
            job=addon_service.job,
            adds_on_request=addon_service,
            refund_type=RefundType.SERVICE.value,
            reason=request.data.get("reason", "Add-on service refund"),
            amount=addon_service.total_price,
            status=RefundStatus.IN_PROGRESS.value,
        )

        return Response(
            {
                "message": "Add-on service refund created successfully.",
                "refund_id": refund.id,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["get"], url_path="list")
    def list_refunds(self, request):
        """
        Get paginated list of refunds with filtering and search capabilities

        Query Parameters:
        - search: Search by Job ID, Client Name, Refund ID
        - refund_type: Filter by refund type (INVENTORY, HOURS, SERVICE, FULL_JOB)
        - refund_reason: Filter by refund reason
        - status: Filter by status
        - date_from: Filter refunds from this date (YYYY-MM-DD)
        - date_to: Filter refunds to this date (YYYY-MM-DD)
        - ordering: Order by field (created_at, -created_at, amount, -amount, etc.)
        """

        queryset = Refund.objects.select_related(
            'job', 'job__client', 'processed_by_coordinator'
        ).all()

        search_query = request.query_params.get('search', None)
        if search_query:
            queryset = queryset.filter(
                Q(id__icontains=search_query)
                | Q(job__id__icontains=search_query)
                | Q(job__client__first_name__icontains=search_query)
                | Q(job__client__last_name__icontains=search_query)
            )

        refund_type = request.query_params.get('refund_type', None)
        if refund_type:
            queryset = queryset.filter(refund_type=refund_type)

        refund_reason = request.query_params.get('refund_reason', None)
        if refund_reason:
            queryset = queryset.filter(refund_reason=refund_reason)

        status_filter = request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        date_from = request.query_params.get('date_from', None)
        date_to = request.query_params.get('date_to', None)

        if date_from:
            try:
                date_from_parsed = parse_date(date_from)
                if date_from_parsed:
                    queryset = queryset.filter(created_at__date__gte=date_from_parsed)
            except ValueError:
                pass

        if date_to:
            try:
                date_to_parsed = parse_date(date_to)
                if date_to_parsed:
                    queryset = queryset.filter(created_at__date__lte=date_to_parsed)
            except ValueError:
                pass

        ordering = request.query_params.get('ordering', '-created_at')
        if ordering:
            valid_orderings = [
                'created_at',
                '-created_at',
                'amount',
                '-amount',
                'status',
                '-status',
                'id',
                '-id',
            ]
            if ordering in valid_orderings:
                queryset = queryset.order_by(ordering)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
