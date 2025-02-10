from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated

from rest_framework.decorators import action
from jobs.models import Category
from jobs.serializers import CategorySerializer
from rest_framework import status
from jobs.enums import CategoryTypes

from users.authentications.logged_in_authentication import UserLoggedInAuthentication


class CategoryViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    @action(detail=False, methods=["get"], url_path="job-categories")
    def categories(self, request):
        try:
            categories = Category.objects.filter(parent_category__isnull=True)
            serializer = self.get_serializer(categories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="job-sub-categories")
    def sub_categories(self, request):
        try:
            category_id = request.query_params.get("job_category_id")
            if not category_id:
                return Response(
                    {"error": "job_category_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Fetch the category
            category = Category.objects.get(id=category_id)

            # Get all subcategories of the category using the related_name "children"
            subcategories = category.children.all()
            serializer = self.get_serializer(subcategories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Category.DoesNotExist:
            return Response(
                {"error": "Category not found"}, status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
