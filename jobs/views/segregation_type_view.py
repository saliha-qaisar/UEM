from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

from django_filters.rest_framework import DjangoFilterBackend
from jobs.enums.categories_type import CategoryTypes
from jobs.enums.job_type import JobType
from jobs.models.category import Category
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions import IsAdminOrSuperAdmin

from jobs.models import SegregationType
from jobs.serializers import SegregationTypeNameSerializer, SegregationTypeSerializer
from jobs.utils import get_segregation_types_against_category, validate_request_keys
from users.permissions.user_permission import Modules
from rest_framework.decorators import action

from users.utils.serializers_utility import clean_error_message
from users.pagination import CustomPagination


@require_module_access(Modules.CATEGORY)
class SegregationTypeViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
    queryset = SegregationType.objects.all()
    serializer_class = SegregationTypeNameSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["skills"]
    skip_module_access_actions = ["list"]
    pagination_class = CustomPagination

    @action(
        detail=False,
        methods=["get"],
        url_path="get-related-types",
        permission_classes=[AllowAny],
    )
    def get_related_types(self, request):
        try:
            category_id = request.query_params.get("sub_category_id", None)
            job_id = request.query_params.get("job_id", None)
            is_active = request.query_params.get("is_active", False)

            if not category_id:
                raise ValueError("sub_category_id is required")

            category = Category.objects.select_related("category_type").get(
                id=category_id
            )
            if category.category_type.name != CategoryTypes.JOB_SUB_CATEGORY:
                raise Exception(f" {category.name } is not a Sub Category.")
            common_skills = None
            employee_count = None

            if job_id:
                from jobs.models import Job

                job = Job.objects.get(id=job_id)

                employee_count = (
                    job.segregation_type.no_of_employees
                    if job.segregation_type.job_type == JobType.FIXED
                    else job.no_of_employees
                )
                common_skills = set(
                    job.segregation_type.skills.values_list("id", flat=True)
                )

            segregation_types = get_segregation_types_against_category(
                category,
                request.user,
                common_skills=common_skills,
                employee_count=employee_count,
                is_active=is_active,
            )
            page = self.paginate_queryset(segregation_types)
            if page is not None:
                serializer = SegregationTypeSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            # If pagination is disabled or empty
            serializer = SegregationTypeSerializer(segregation_types, many=True)
            return Response(
                {"data": serializer.data, "details": "Success"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
