from django.forms import ValidationError
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework.response import Response
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.models import ContactSupport
from users.permissions.user_permission import Modules
from users.serializers import ContactSupportSerializer
from users.permissions import IsAdminOrSuperAdmin
from users.utils import (
    format_serializer_errors,
    clean_error_message,
)
from users.enums import GeneralActions
from users.pagination import CustomPagination


@require_module_access(Modules.CONTACT_SUPPORT)
class ContactSupportViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ContactSupport.objects.all()
    serializer_class = ContactSupportSerializer
    pagination_class = CustomPagination

    skip_module_access_actions = ["get-contact-support"]

    def get_permissions(self):
        if self.action in [
            GeneralActions.CREATE,
            GeneralActions.UPDATE,
            GeneralActions.PARTIAL_UPDATE,
        ]:
            self.permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
        else:
            self.permission_classes = [IsAuthenticated]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            data = request.data

            existing_record = ContactSupport.objects.first()

            if existing_record:
                serializer = self.get_serializer(existing_record, data=data)
            else:
                # Else, create a new one
                serializer = self.get_serializer(data=data)
            if serializer.is_valid():
                serializer.save()
            else:
                raise ValidationError(format_serializer_errors(serializer=serializer))

            return Response(
                serializer.data,
                status=(
                    status.HTTP_201_CREATED
                    if not existing_record
                    else status.HTTP_200_OK
                ),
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
            serializer = self.get_serializer(instance, data=request.data)
            if serializer.is_valid(raise_exception=True):
                serializer.save()
                return Response(
                    {
                        "details": "Contact Support updated successfully",
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            raise Exception(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="get-contact-support")
    def get_contact_support(self, request):
        try:
            contact_support = ContactSupport.objects.first()
            return Response(ContactSupportSerializer(instance=contact_support).data)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
