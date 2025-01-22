from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from jobs.models import JobCategory
from jobs.serializers import JobCategorySerializer, JobSubCategorySerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from users.permissions import IsAdminOrSuperAdmin


class JobCategoryViewSet(ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = JobCategory.objects.all()
    serializer_class = JobCategorySerializer

    def get_permissions(self):
        """
        Instantiates and returns the list of permissions that this view requires.
        """
        if self.action in ["create", "update", "partial_update", "destroy"]:
            permission_classes = [IsAdminOrSuperAdmin]
        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter JobCategories by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = JobCategory.objects.all()

        for field, value in request.query_params.items():
            if hasattr(JobCategory, field):
                queryset = queryset.filter(**{field: value})

        serializer = JobCategorySerializer(queryset, many=True)
        return Response(serializer.data)
