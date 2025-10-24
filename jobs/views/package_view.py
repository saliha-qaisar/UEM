from django.db import transaction
from django.db.models import Q

from django_filters.rest_framework import DjangoFilterBackend

from rest_framework import status, filters
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny


from jobs.models import Package, SegregationType
from jobs.serializers import PackageSerializer, PackageCreateSerializer
from jobs.utils import (
    validate_request_keys,
    upload_media,
    validate_pricing,
    validate_frequency_alignment,
    validate_services,
    get_valid_dates_excluding_holidays,
)
from jobs.constants import SUBSCRIPTION_OPTIONAL_KEYS, SUBSCRIPTION_REQUIRED_KEYS
from jobs.enums import MediaType, PackageStatus
from jobs.filter_sets import PackageFilter


from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.enums.leaves_types_status import LeavesTypesStatus
from users.permissions.user_permission import Modules
from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)
from users.utils import get_user_from_token
from users.pagination import CustomPagination


@require_module_access(Modules.SUBSCRIPTION)
class PackageViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Package.objects.all()
    serializer_class = PackageSerializer
    filter_backends = [
        filters.SearchFilter,
        DjangoFilterBackend,
    ]
    filterset_class = PackageFilter
    search_fields = [
        "name",
        "plan_type",
        "frequency_type",
    ]
    pagination_class = CustomPagination
    skip_module_access_actions = ["get-active-packages"]

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    validate_request_keys(
                        request.data,
                        SUBSCRIPTION_REQUIRED_KEYS,
                        SUBSCRIPTION_OPTIONAL_KEYS,
                    )
                    request_data = request.data.copy()
                    user = get_user_from_token(request)

                    banner = request_data.get("banner", None)

                    ###  =================Validate services=================
                    services = request_data.pop("services", [])
                    if len(banner) > 1 or len(banner) == 0:
                        raise Exception("One banner is required for package.")
                    request_data.pop("banner", None)

                    services_set = validate_services(services) if services else []
                    segregation_ids = [s["segregation_id"] for s in services_set]

                    valid_services = list(
                        SegregationType.objects.filter(id__in=segregation_ids)
                    )

                    if len(valid_services) != len(services_set):
                        raise Exception("Duplicates service ids are not allowed")

                    request_data["coordinator"] = user
                    if request_data["status"] == PackageStatus.PUBLISHED.value:
                        request_data["status"] = PackageStatus.ACTIVE.value

                    frequency_type = request_data.get("frequency_type")
                    visit_count = int(request_data.get("visits_count", 0))
                    validity = int(request_data.get("validity", 0))

                    validate_frequency_alignment(frequency_type, visit_count, validity)
                    validate_pricing(
                        float(request_data["flat_price"]),
                        float(request_data["total_price"]),
                        float(request_data["discount"]),
                    )
                    request_data["services"] = services_set
                    request_data["per_visit_duration"] = sum(
                        service["duration_hours"] for service in services_set
                    )
                    request_data["workers_count"] = sum(
                        service["workers_count"] for service in services_set
                    )

                    serializer = PackageCreateSerializer(data=request_data)

                    if serializer.is_valid():
                        package = serializer.save()
                        if banner:
                            upload_media(
                                media_urls=banner,
                                object=package,
                                user=user,
                                media_type=MediaType.DEFAULT.value,
                            )

                        return Response(
                            {
                                "details": "Package created successfully",
                                "data": PackageSerializer(package).data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                except Exception as e:

                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))

                    return Response(
                        {"error": f"{err_message}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))

            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=["patch"], url_path="change-status")
    def change_status(self, request, pk=None):
        try:
            package = self.get_object()
            current_status = package.status
            requested_status = request.data.get("status")

            if not requested_status:
                return Response(
                    {"error": "Status field is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if requested_status == PackageStatus.PUBLISHED:
                if current_status != PackageStatus.DRAFT:
                    return Response(
                        {"error": "Only draft packages can be published."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                requested_status = PackageStatus.ACTIVE

            elif requested_status == PackageStatus.ACTIVE:
                if current_status == PackageStatus.DRAFT:
                    return Response(
                        {"error": "Draft packages cannot be activated."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                requested_status = PackageStatus.ACTIVE

            elif requested_status == PackageStatus.INACTIVE:
                if current_status != PackageStatus.ACTIVE:
                    return Response(
                        {"error": "Only active packages can be marked inactive."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                requested_status = PackageStatus.INACTIVE

            else:
                return Response(
                    {"error": f"Invalid status: {requested_status}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = self.get_serializer(
                package, data={"status": requested_status}, partial=True
            )
            if serializer.is_valid():
                instance = serializer.save()
                instance.refresh_from_db()
            else:
                raise Exception(format_serializer_errors(serializer=serializer))

            return Response(
                PackageSerializer(instance).data,
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            message = clean_error_message(str(e))
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-active-packages",
        permission_classes=[AllowAny],
    )
    def get_active_packages(self, request):
        try:
            queryset = self.filter_queryset(self.get_queryset())
            packages = queryset.filter(status=PackageStatus.ACTIVE)

            search_term = request.query_params.get("search")
            if search_term:
                packages = packages.filter(
                    Q(name__icontains=search_term)
                    | Q(plan_type__icontains=search_term)
                    | Q(frequency_type__icontains=search_term)
                )
            page = self.paginate_queryset(packages)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = self.get_serializer(packages, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True,
        methods=["get"],
        url_path="get-package-valid-dates",
        permission_classes=[AllowAny],
    )
    def get_subscriptions_valid_dates(self, request, *args, **kwargs):
        try:

            instance = self.get_object()
            if instance.status != PackageStatus.ACTIVE:
                raise Exception("Package is not active")

            first_date = request.query_params.get("first_date", None)
            dates, increment_count = get_valid_dates_excluding_holidays(
                instance, first_date
            )

            return Response(
                {"data": dates[:increment_count]},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
