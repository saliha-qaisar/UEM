from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from rest_framework.filters import SearchFilter

from django_filters.rest_framework import DjangoFilterBackend


from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.constants.user import SKILL_PRIVATE_ACTIONS
from users.decorators.module_access_decorators import require_module_access
from users.models import Skill
from users.permissions.user_permission import Modules
from users.serializers.skill_serializer import SkillSerializer
from users.permissions import IsAdminOrSuperAdmin
from users.utils import format_serializer_errors
from users.filter_sets import SkillFilter
from users.enums import SkillResponse, DeliveryWorkerSkill
from users.utils.serializers_utility import clean_error_message
from users.pagination import CustomPagination


@require_module_access(Modules.SKILL)
class SkillViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name", "description"]
    filterset_class = SkillFilter
    pagination_class = CustomPagination
    skip_module_access_actions = ["list", "retrieve", "get-jobs-valid-skills"]

    def get_permissions(self):
        if self.action in SKILL_PRIVATE_ACTIONS:
            return [IsAdminOrSuperAdmin()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:

            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                skill = serializer.save()
                return Response(
                    {
                        "details": SkillResponse.SKILL_201_CREATION,
                        "data": self.serializer_class(skill).data,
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
                {"error": f"{SkillResponse.SKILL_400_CREATION_ERROR} {err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def destroy(self, request, *args, **kwargs):
        skill = self.get_object()
        skill_employees = skill.employee_skills.all()
        if not skill_employees:
            super().destroy(request, *args, **kwargs)
            return Response(
                {"details": SkillResponse.SKILL_204_DELETION},
                status=status.HTTP_204_NO_CONTENT,
            )
        else:
            employee_count = skill.employee_skills.count()
            return Response(
                {
                    "error": f"{employee_count} {SkillResponse.SKILL_400_EMPLOYEE_ASSOCIATION}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):
        try:
            isinstance = self.get_object()
            serializer = SkillSerializer(isinstance, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(
                    {
                        "details": SkillResponse.SKILL_200_UPDATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{SkillResponse.SKILL_400_UPDATION_ERROR} {err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            isinstance = self.get_object()
            serializer = SkillSerializer(isinstance, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(
                    {
                        "details": SkillResponse.SKILL_200_UPDATION,
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{SkillResponse.SKILL_400_PARTIAL_UPDATION} {err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="get-jobs-valid-skills")
    def get_jobs_valid_skills(self, request):
        skills = Skill.objects.all().exclude(
            name=DeliveryWorkerSkill.DELIVERY_WORKER.value
        )
        name = request.query_params.get("name")
        if name:
            skills = skills.filter(name=name)

        search = request.query_params.get("search")
        if search:
            skills = skills.filter(name__icontains=search)
        if request.query_params.get("page", None):
            page = self.paginate_queryset(skills)
            if page is not None:
                serializer = SkillSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)
        serializer = SkillSerializer(skills, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
