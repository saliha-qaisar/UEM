from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from users.authentications.logged_in_authentication import UserLoggedInAuthentication

from users.constants.user import SKILL_PRIVATE_ACTIONS
from users.models import Skill
from users.serializers.skill_serializer import SkillSerializer
from users.permissions import IsAdminOrSuperAdmin
from rest_framework.response import Response
from rest_framework import status
from users.utils import format_serializer_errors
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter
from users.filter_sets import SkillFilter


class SkillViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name", "description"]
    filterset_class = SkillFilter

    def get_permissions(self):
        if self.action in SKILL_PRIVATE_ACTIONS:
            return [IsAdminOrSuperAdmin()]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            # Attempt to create the object
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                # Save the object using the serializer
                skill = serializer.save()
                return Response(
                    {
                        "details": "Skill created successfully",
                        "data": self.serializer_class(
                            skill
                        ).data,  # Serialize the saved instance
                    },
                    status=status.HTTP_201_CREATED,
                )
            else:
                return Response(
                    {"error": format_serializer_errors(serializer=serializer)},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        except Exception as e:
            return Response(
                {"error": f"An error occurred while creating the skill.{str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def destroy(self, request, *args, **kwargs):
        skill = self.get_object()
        skill_employees = skill.employee_skills.all()
        if not skill_employees:
            super().destroy(request, *args, **kwargs)
            return Response(
                {"details": "Skill deleted successfully."},
                status=status.HTTP_204_NO_CONTENT,
            )
        else:
            employee_count = skill.employee_skills.count()
            return Response(
                {
                    "error": f"{employee_count} workers are associated with this skillset. Please remove all workers first."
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
                    {"details": "Skill updated successfully.", "data": serializer.data},
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {"error": f"An error occurred while updating the skill.{str(e)}"},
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
                        "details": "Skill was partially updated.",
                        "data": serializer.data,
                    },
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"error": format_serializer_errors(serializer=serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return Response(
                {
                    "error": f"An error occurred while partially updating the skill.{str(e)}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
