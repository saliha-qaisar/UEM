from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


from inventories.models import Batch
from inventories.serializers import BatchItemSerializer

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.utils import format_serializer_errors, clean_error_message


@require_module_access(Modules.INVENTORY)
class BatchViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Batch.objects.all()
    serializer_class = BatchItemSerializer

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            allowed_fields = {
                "barcode",
                "warranty",
                "markup",
            }
            incoming_fields = set(request.data.keys())
            disallowed = incoming_fields - allowed_fields
            if disallowed:
                return Response(
                    {
                        "error": f"Fields not allowed for batch update: {', '.join(disallowed)}"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            instance = self.get_object()
            updated_data = {}

            if request.data.get("barcode") is not None:
                updated_data["batch_number"] = request.data.get("barcode")

            if request.data.get("warranty") is not None:
                updated_data["warranty"] = request.data.get("warranty")

            if request.data.get("markup") is not None:
                updated_data["markup"] = request.data.get("markup")

            serializer = self.get_serializer(instance, data=updated_data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
