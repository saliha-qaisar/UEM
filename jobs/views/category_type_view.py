from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from jobs.enums import CategoryTypeResponse
from jobs.models import CategoryType
from jobs.serializers import CategoryTypeSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class CategoryTypeViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = CategoryType.objects.all()
    serializer_class = CategoryTypeSerializer

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter  by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = CategoryType.objects.all()

        for field, value in request.query_params.items():
            if hasattr(CategoryType, field):
                queryset = queryset.filter(**{field: value})

        serializer = CategoryTypeSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["patch"], url_path="add_parent_of_a_category")
    def add_parent_of_a_category(self, request, pk=None):
        """
        Custom endpoint to add parent of a category.
        Pass query parameters in the request to filter the data.
        """
        category = self.get_object()
        parent_id = request.query_params.get("parent_id")

        if not parent_id:
            return Response(
                {"error": CategoryTypeResponse.CATEGORY_TYPE_400_PARENT_ID},
                status=status.HTTP_400_BAD_REQUEST,
            )
        parent = CategoryType.objects.filter(id=parent_id).first()

        if not parent:
            return Response(
                {"error": CategoryTypeResponse.CATEGORY_TYPE_400_PARENT_CATEGORY},
                status=status.HTTP_400_BAD_REQUEST,
            )

        category.add_parent(parent)
        serializer = CategoryTypeSerializer(category)
        return Response(serializer.data)

    @action(detail=True, methods=["patch"], url_path="add_child_of_a_category")
    def add_child_of_a_category(self, request, pk=None):
        """
        Custom endpoint to add parent of a category.
        Pass query parameters in the request to filter the data.
        """
        category = self.get_object()
        parent_id = request.query_params.get("child_id")

        if not parent_id:
            return Response(
                {"error": CategoryTypeResponse.CATEGORY_TYPE_400_CHILD_ID},
                status=status.HTTP_400_BAD_REQUEST,
            )
        parent = CategoryType.objects.filter(id=parent_id).first()

        if not parent:
            return Response(
                {"error": CategoryTypeResponse.CATEGORY_TYPE_400_CHILD_CATEGORY},
                status=status.HTTP_400_BAD_REQUEST,
            )

        category.add_child(parent)
        serializer = CategoryTypeSerializer(category)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="get_all_hierarchy")
    def get_all_hierarchy(self, request):
        """
        Custom endpoint to get all hierarchy.
        Pass query parameters in the request to filter the data.
        """
        categories = CategoryType.get_full_hierarchy()
        serializer = CategoryTypeSerializer(categories, many=True)
        return Response(serializer.data)
