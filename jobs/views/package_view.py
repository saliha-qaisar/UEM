from django.db import transaction

from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny

from inventories.utils.item_utils import parse_skill_set

from jobs.models import Package, SegregationType
from jobs.serializers import PackageSerializer
from jobs.utils import validate_request_keys, upload_media
from jobs.constants import SUBSCRIPTION_OPTIONAL_KEYS, SUBSCRIPTION_REQUIRED_KEYS
from jobs.enums import MediaType, PackageStatus

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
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
                    request_data = request.POST.copy()
                    user = get_user_from_token(request)

                    banner = request_data.getlist("banner", None)
                    services = request_data.pop("services", [])
                    if len(banner) > 1:
                        raise Exception("You can only upload one banner.")
                    request_data.pop("banner", None)

                    services_set = parse_skill_set(services) if services else []
                    valid_services = []
                    if services_set:
                        valid_services = list(
                            SegregationType.objects.filter(id__in=services_set)
                        )

                    if len(valid_services) != len(services_set):
                        raise Exception("One or more services IDs are invalid.")
                    request_data["coordinator"] = user
                    if request_data["status"] == PackageStatus.PUBLISHED.value:
                        request_data["status"] = PackageStatus.ACTIVE.value

                    serializer = self.get_serializer(data=request_data)

                    if serializer.is_valid():
                        package = serializer.save()
                        if banner:

                            upload_media(
                                media_urls=banner,
                                object=package,
                                user=user,
                                media_type=MediaType.DEFAULT.value,
                            )
                        package.services.set(valid_services)

                        package.refresh_from_db()

                        return Response(
                            PackageSerializer(package).data,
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
                {"error": f"{err_message}"},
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

            # --- Rules ---
            if requested_status == PackageStatus.PUBLISHED:
                if current_status != PackageStatus.DRAFT:
                    return Response(
                        {"error": "Only draft packages can be published."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                package.status = PackageStatus.PUBLISHED

            elif requested_status == PackageStatus.ACTIVE:
                if current_status == PackageStatus.DRAFT:
                    return Response(
                        {"error": "Draft packages cannot be activated."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                package.status = PackageStatus.ACTIVE

            elif requested_status == PackageStatus.INACTIVE:
                if current_status != PackageStatus.ACTIVE:
                    return Response(
                        {"error": "Only active packages can be marked inactive."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                package.status = PackageStatus.INACTIVE

            else:
                return Response(
                    {"error": f"Invalid status: {requested_status}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = self.get_serializer(package, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
            else:
                raise Exception(format_serializer_errors(serializer=serializer))

            return Response(
                PackageSerializer(package).data,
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
            packages = Package.objects.filter(status=PackageStatus.ACTIVE)
            page = self.paginate_queryset(packages)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = self.get_serializer(packages, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
