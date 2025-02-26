from rest_framework import status, viewsets
from rest_framework.response import Response

from users.models import Vendor
from users.serializers import VendorSerializer, VendorRegistrationSerializer
from users.utils import format_serializer_errors
from users.enums import VendorResponse
from users.authentications import UserLoggedInAuthentication
from users.permissions import CustomUserPermission
from rest_framework.permissions import IsAuthenticated


class VendorViewSet(viewsets.ModelViewSet):
    queryset = Vendor.objects.all()
    serializer_class = VendorSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]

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
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
