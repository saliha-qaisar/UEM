from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter

from django_filters.rest_framework import DjangoFilterBackend

from users.decorators.module_access_decorators import require_module_access
from users.models import Vendor
from users.permissions.user_permission import Modules
from users.serializers import VendorSerializer, VendorRegistrationSerializer
from users.utils import format_serializer_errors, clean_error_message
from users.enums import VendorResponse
from users.authentications import UserLoggedInAuthentication
from users.permissions import VendorPermission

from users.pagination import CustomPagination
from users.filter_sets import VendorFilter


@require_module_access(Modules.INVENTORY)
class VendorViewSet(viewsets.ModelViewSet):
    queryset = Vendor.objects.all()
    serializer_class = VendorSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, VendorPermission]
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = VendorFilter
    search_fields = ["company_name", "vat_number", "crn", "iban", "email", "first_name"]
    pagination_class = CustomPagination

    def create(self, request, *args, **kwargs):
        try:
            serializer = VendorRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(
                    {
                        "details": VendorResponse.VENDOR_201_CREATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )
