import os
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.db import transaction

from jobs.utils.request_utility import validate_request_keys
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.models import ServiceLocation
from users.permissions.user_permission import Modules
from users.serializers import ServiceLocationSerializer, ServiceLocationUpdateSerializer
from users.pagination import CustomPagination


from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)
from dotenv import load_dotenv

load_dotenv(override=True)


RADIUS = int(os.getenv("LOCATION_RADIUS_BOUNDARY", 25))


@require_module_access(Modules.LOCATION)
class ServiceLocationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing serviceable locations with GeoDjango support.
    Provides CRUD operations and location validation using PostGIS.
    """

    queryset = ServiceLocation.objects.all()
    serializer_class = ServiceLocationSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination
    skip_module_access_actions = ["list", "get-active-locations"]

    def get_serializer_class(self):
        if self.action == "update":
            return ServiceLocationUpdateSerializer

        return ServiceLocationSerializer

    def get_queryset(self):
        """Filter queryset based on query parameters"""
        queryset = ServiceLocation.objects.all()
        city = self.request.query_params.get("city", None)
        district = self.request.query_params.get("district", None)
        if city:
            queryset = queryset.filter(city__icontains=city)
        if district:
            queryset = queryset.filter(district__icontains=district)

        is_active = self.request.query_params.get("is_active", None)
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == "true")

        search = self.request.query_params.get("search", None)
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(postal_code__icontains=search)
            )

        return queryset

    def create(self, request, *args, **kwargs):
        with transaction.atomic():
            try:
                validate_request_keys(
                    request.data,
                    [
                        "title",
                        "city",
                        "district",
                        "radius_km",
                        "coordinates",
                    ],
                    ["street", "building_number", "postal_code", "google_maps_url"],
                )

                serializer = self.get_serializer(data=request.data)
                if serializer.is_valid():
                    self.perform_create(serializer)
                    headers = self.get_success_headers(serializer.data)
                    return Response(
                        serializer.data, status=status.HTTP_201_CREATED, headers=headers
                    )
                else:
                    return Response(
                        {"error": format_serializer_errors(serializer=serializer)},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            except Exception as e:
                transaction.set_rollback(True)
                err_message = clean_error_message(str(e))
                return Response(
                    {"error": f"{err_message}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

    def update(self, request, *args, **kwargs):
        try:
            validate_request_keys(
                request.data,
                [
                    "title",
                    "city",
                    "district",
                    "radius_km",
                    "coordinates",
                ],
                ["street", "building_number", "postal_code", "google_maps_url"],
            )
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": format_serializer_errors(serializer=serializer)},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="cities")
    def get_cities(self, request):
        """
        Get list of all cities with serviceable locations for form dropdown.
        """
        cities = (
            ServiceLocation.objects.values_list("city", flat=True)
            .distinct()
            .order_by("city")
        )

        return Response(
            {
                "cities": list(cities),
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="districts")
    def get_districts(self, request):
        """
        Get list of districts for a specific city for form dropdown.

        """
        city = request.query_params.get("city")
        if not city:
            return Response(
                {"error": "City parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        districts = (
            ServiceLocation.objects.filter(city__iexact=city)
            .values_list("district", flat=True)
            .distinct()
            .order_by("district")
        )

        return Response(
            {
                "city": city,
                "districts": list(districts),
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["patch"], url_path="toggle-status")
    def toggle_status(self, request, pk=None):
        """
        Toggle the active status of a location.

        PATCH /api/service-locations/{id}/toggle-status/
        """
        location = get_object_or_404(ServiceLocation, pk=pk)
        location.is_active = not location.is_active
        location.save()

        serializer = ServiceLocationSerializer(location)
        return Response(
            {
                "message": f'Location {"activated" if location.is_active else "deactivated"} successfully',
                "location": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="get-active-locations")
    def get_active_locations(self, request):
        try:
            locations = ServiceLocation.objects.filter(is_active=True)
            page = self.paginate_queryset(locations)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(locations, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
