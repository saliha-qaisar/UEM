from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from jobs.models import Job
from jobs.serializers import JobSerializer, AttachmentSerializer
from jobs.utils import (
    get_jobs_by_type,
    get_jobs_against_sub_category,
    get_jobs_against_category,
)

from users.utils import format_serializer_errors


def process_job_data(request):
    attachments_data = []
    attachment_keys = [key for key in request.data.keys() if "attachments" in key]

    if attachment_keys:
        max_index = max(
            [int(key.split("[")[1].split("]")[0]) for key in attachment_keys]
        )

        for i in range(max_index + 1):
            media = request.data.getlist(f"attachments[{i}][media]")
            upload_by = request.data.getlist(f"attachments[{i}][upload_by]")
            if media and upload_by:
                attachments_data.append({"media": media[0], "upload_by": upload_by[0]})

    job_data = {
        key: value for key, value in request.data.items() if "attachments" not in key
    }

    employees_data = job_data.get("employees", None)
    if employees_data:
        if isinstance(employees_data, str):
            employees_data = [int(emp.strip()) for emp in employees_data.split(",")]
        elif isinstance(employees_data, list):
            employees_data = [int(emp) for emp in employees_data]

        job_data["employees"] = employees_data

    return job_data, attachments_data


def save_attachments(attachments_data, job):
    """
    Function to save attachments for a job.
    This can be reused across create, update, and partial_update methods.
    """

    for attachment_data in attachments_data:
        attachment_data["job"] = job.id
        attachment_serializer = AttachmentSerializer(data=attachment_data)
        if attachment_serializer.is_valid():
            attachment_serializer.save()
        else:
            return Response(
                {"error": format_serializer_errors(serializer=attachment_serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )
    return None


class JobViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Job.objects.all()
    serializer_class = JobSerializer
    parser_classes = (
        MultiPartParser,
        FormParser,
    )

    def create(self, request, *args, **kwargs):

        job_data, attachments_data = process_job_data(request=request)
        job_serializer = self.get_serializer(data=job_data)
        if job_serializer.is_valid():
            job = job_serializer.save()

            response = save_attachments(attachments_data, job)
            if response:
                return response

            return Response(job_serializer.data, status=status.HTTP_201_CREATED)

        else:
            return Response(
                {"error": format_serializer_errors(serializer=job_serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def update(self, request, *args, **kwargs):

        job_data, attachments_data = process_job_data(request=request)
        job = self.get_object()
        job_serializer = self.get_serializer(job, data=job_data)
        if job_serializer.is_valid():

            job = job_serializer.save()
            response = save_attachments(job, attachments_data)
            if response:
                return response
            return Response(job_serializer.data, status=status.HTTP_200_OK)

        else:
            return Response(
                {"error": format_serializer_errors(serializer=job_serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):

        job_data, attachments_data = process_job_data(request=request)
        job = self.get_object()
        job_serializer = self.get_serializer(job, data=job_data, partial=True)
        if job_serializer.is_valid():

            job = job_serializer.save()
            response = save_attachments(job, attachments_data)
            if response:
                return response

            return Response(job_serializer.data, status=status.HTTP_200_OK)

        else:
            return Response(
                {"error": format_serializer_errors(serializer=job_serializer)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="filter")
    def filter(self, request):
        """
        Custom endpoint to filter  by any field.
        Pass query parameters in the request to filter the data.
        """
        queryset = Job.objects.all()

        for field, value in request.query_params.items():
            if hasattr(Job, field):
                queryset = queryset.filter(**{field: value})

        serializer = JobSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="get-jobs-against-type")
    def get_jobs_against_type(self, request):
        try:

            job_sub_category_type_id = request.query_params.get(
                "job_sub_category_type_id"
            )
            jobs = get_jobs_by_type(job_sub_category_type_id)

            return Response(
                {"data": JobSerializer(instance=jobs, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-jobs-against-sub-category")
    def get_jobs_against_sub_category(self, request):
        try:

            job_sub_category_type_id = request.query_params.get("job_sub_category_id")
            jobs = get_jobs_against_sub_category(job_sub_category_type_id)

            return Response(
                {"data": JobSerializer(instance=jobs, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="get-jobs-against-category")
    def get_jobs_against_category(self, request):
        try:

            job_category_type_id = request.query_params.get("job_category_id")
            jobs = get_jobs_against_category(job_category_type_id)

            return Response(
                {"data": JobSerializer(instance=jobs, many=True).data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
