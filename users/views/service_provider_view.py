from datetime import datetime
import json
from rest_framework import status, viewsets
from rest_framework.response import Response
from users.permissions import (
    CustomUserPermission,
    IsserviceProviderActive,
    CanUpdateOrDeleteServiceprovider,
    CanCreateOrViewAllServiceprovider,
    CanViewOffboardedServiceprovider,
)
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.constants.user import EMPLOYEE_PUBLIC_ACTIONS
from users.enums.user_actions import GeneralActions
from users.models import ServiceProvider
from users.serializers import (
    ServiceProviderSerializer,
    ServiceProviderRegistrationSerializer,
)
from users.utils import format_serializer_errors
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from users.views import validate_employee_request, EmployeePagination


class ServiceProviderViewSet(viewsets.ModelViewSet):
    queryset = ServiceProvider.objects.all()
    serializer_class = ServiceProviderSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, CustomUserPermission]
    pagination_class = EmployeePagination

    def get_permissions(self):
        if self.action in EMPLOYEE_PUBLIC_ACTIONS:
            return []
        if self.action in [GeneralActions.Login]:
            return [IsserviceProviderActive()]
        if self.action in [
            GeneralActions.Retrieve,
            GeneralActions.List,
            GeneralActions.CREATE,
        ]:
            return [IsAuthenticated(), CanCreateOrViewAllServiceprovider()]
        elif self.action in [
            GeneralActions.PARTIAL_UPDATE,
            GeneralActions.UPDATE,
            GeneralActions.DESTROY,
        ]:
            return [IsAuthenticated(), CanUpdateOrDeleteServiceprovider()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            post_data = request.POST.copy()
            validate_employee_request(post_data)
            shifts_string = post_data["shifts"]
            if shifts_string:
                shifts_dict = json.loads(shifts_string)
            effective_date = post_data["effective_date"]
            effective_date = datetime.strptime(effective_date, "%Y-%m-%d")
            post_data["shifts"] = json.dumps(shifts_dict)

            serializer = ServiceProviderRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(
                    {
                        "details": "Service Provider account created successfully",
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
