from django.db import transaction

from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from inventories.utils.item_utils import parse_skill_set

from jobs.models import Package, SegregationType
from jobs.serializers import PackageSerializer
from jobs.utils import validate_request_keys, upload_media
from jobs.constants import SUBSCRIPTION_OPTIONAL_KEYS, SUBSCRIPTION_REQUIRED_KEYS
from jobs.enums import MediaType

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)
from users.utils import get_user_from_token


@require_module_access(Modules.SUBSCRIPTION)
class PackageViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Package.objects.all()
    serializer_class = PackageSerializer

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
