from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status

from django_filters.rest_framework import DjangoFilterBackend

from jobs.utils.request_utility import validate_request_keys
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.models import Address, Employee
from users.serializers import AddressSerializer
from users.permissions import IsAdminOrSuperAdmin
from users.utils import (
    format_serializer_errors,
    clean_error_message,
    get_user_from_token,
    validate_address_boundry,
)
from users.pagination import CustomPagination
from users.permissions import AddressPermission, IsUserAddress


class AddressViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, AddressPermission]
    queryset = Address.objects.all()
    serializer_class = AddressSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter]
    search_fields = ["address"]
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action == "destroy":
            self.permission_classes = [IsAuthenticated, IsUserAddress]
        return super(AddressViewSet, self).get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            validate_request_keys(
                request.data,
                [
                    "address",
                    "latitude",
                    "longitude",
                    "user",
                    "active",
                ],
                ["title"],
            )

            serializer = self.get_serializer(data=request.data)
            validate_address_boundry(
                request.user, request.data["latitude"], request.data["longitude"]
            )
            if serializer.is_valid():
                Address.objects.filter(user=request.user).update(active=False)
                serializer.save()

                return Response(
                    {
                        "details": "Address created successfully",
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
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

    def update(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            validate_request_keys(
                request.data,
                [
                    "address",
                    "latitude",
                    "longitude",
                    "active",
                ],
                ["title"],
            )
            request_data = request.data.copy()
            request_data["user"] = instance.user.id

            serializer = self.get_serializer(data=request_data, instance=instance)
            validate_address_boundry(
                instance.user, request.data["latitude"], request.data["longitude"]
            )
            if serializer.is_valid():
                serializer.save()

                return Response(
                    {
                        "details": "Address Updated successfully",
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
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

    def partial_update(self, request, *args, **kwargs):
        try:
            instance = self.get_object()

            if not request.data:
                raise Exception(
                    "No data provided. Please include at least one field to update."
                )

            validate_request_keys(
                request.data,
                optional_keys=[
                    "address",
                    "latitude",
                    "longitude",
                    "active",
                    "title",
                ],
            )

            latitude = request.data.get("latitude", None)
            longitude = request.data.get("longitude", None)

            if (latitude is not None and longitude is None) or (
                latitude is None and longitude is not None
            ):
                raise Exception(
                    "Both latitude and longitude must be provided together."
                )

            request_data = request.data.copy()
            request_data["user"] = instance.user.id

            serializer = self.get_serializer(
                data=request_data, instance=instance, partial=True
            )

            if latitude is not None and longitude is not None:
                validate_address_boundry(instance.user, latitude, longitude)

            if serializer.is_valid():
                serializer.save()

                return Response(
                    {
                        "details": "Address Updated successfully",
                        "data": serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )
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

    @action(
        detail=False,
        methods=["get"],
        url_path="get-addresses-of-employees",
        permission_classes=[IsAdminOrSuperAdmin],
    )
    def get_addresses_of_employees(self, request):
        try:
            query_param = request.query_params.get("employee_id")
            if not query_param:
                raise ValueError("employee_id is required")
            employee = Employee.objects.get(id=query_param)

            addresses = Address.objects.filter(user=employee)
            page = self.paginate_queryset(addresses)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(addresses, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="get-my-addresses")
    def get_my_addresses(self, request):

        employee = get_user_from_token(request)

        addresses = Address.objects.filter(user=employee)
        page = self.paginate_queryset(addresses)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(addresses, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
