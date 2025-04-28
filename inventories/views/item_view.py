from django_filters.rest_framework import DjangoFilterBackend

from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter

from inventories.models import Item, ItemCategory
from inventories.serializers import ItemSerializer
from inventories.filter_sets import ItemFilter

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.views.employee_view import CustomPagination
from users.utils import format_serializer_errors, clean_error_message


class ItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = ItemFilter
    pagination_class = CustomPagination
    search_fields = ["name", "batches__batch_number", "barcode"]

    def create(self, request, *args, **kwargs):
        try:
            request_data = request.POST.copy()
            category_name = request_data.get("category", None)
            if category_name:
                request_data.pop("category")
                category, _ = ItemCategory.objects.get_or_create(name=category_name)
                request_data["category"] = category.id
            else:
                raise Exception("Category is required")
            if request.FILES.get("image", None):

                request_data["image"] = request.FILES.get("image", None)
            serializer = self.get_serializer(data=request_data)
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
            item = self.get_object()
            serializer = self.get_serializer(item, data=request.data, partial=True)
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
