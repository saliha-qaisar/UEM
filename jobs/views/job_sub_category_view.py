from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from jobs.models import JobSubcategory
from jobs.serializers import JobCategorySerializer, JobSubCategorySerializer
from jobs.serializers.slot_serializer import SlotSerializer

from users.permissions import IsAdminOrSuperAdmin


class JobSubCategoryViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = JobSubcategory.objects.all()
    serializer_class = JobSubCategorySerializer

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
        queryset = JobSubcategory.objects.all()

        for field, value in request.query_params.items():
            if hasattr(JobSubcategory, field):
                queryset = queryset.filter(**{field: value})

        serializer = JobCategorySerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="get_slots_of_sub_categories")
    def get_slots_of_sub_categories(self, request):
        """
        Custom endpoint to get Jobsubcategories of that jobCategories by any field.
        Pass query parameters in the request to filter the data.

        """
        job_sub_category_id = request.query_params.get("job_sub_category_id")
        job_sub_category_name = request.query_params.get("job_sub_category_name")
        params = {}
        if job_sub_category_id:
            params["id"] = int(job_sub_category_id)
        if job_sub_category_name:
            params["name"] = job_sub_category_name

        job_sub_category = JobSubcategory.objects.get(**params)
        queryset = job_sub_category.slots.all()
        serializer = SlotSerializer(queryset, many=True)
        return Response(serializer.data)
