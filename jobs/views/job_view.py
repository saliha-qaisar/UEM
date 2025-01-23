from rest_framework.viewsets import ModelViewSet
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework import status

from jobs.models import Job
from jobs.serializers import JobSerializer, AttachmentSerializer


def process_job_data(request):
    attachments_data = []
    attachment_keys = [key for key in request.data.keys() if "attachments" in key]

    if attachment_keys:
        max_index = max(
            [int(key.split("[")[1].split("]")[0]) for key in attachment_keys]
        )

        for i in range(max_index + 1):
            print("here is the indec", i)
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


class JobViewSet(ModelViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Job.objects.all()
    serializer_class = JobSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        job_data, attachments_data = process_job_data(request=request)
        job_serializer = self.get_serializer(data=job_data)
        if job_serializer.is_valid():
            job = job_serializer.save()
            for attachment_data in attachments_data:
                attachment_data["job"] = job.id
                attachment_serializer = AttachmentSerializer(data=attachment_data)
                if attachment_serializer.is_valid():
                    attachment_serializer.save()
                else:
                    return Response(
                        attachment_serializer.errors, status=status.HTTP_400_BAD_REQUEST
                    )

            return Response(job_serializer.data, status=status.HTTP_200_OK)

        else:
            return Response(job_serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        job_data, attachments_data = process_job_data(request=request)
        job = self.get_object()
        job_serializer = self.get_serializer(job, data=job_data)
        if job_serializer.is_valid():

            job = job_serializer.save()
            for attachment_data in attachments_data:
                attachment_data["job"] = job.id
                attachment_serializer = AttachmentSerializer(data=attachment_data)
                if attachment_serializer.is_valid():
                    attachment_serializer.save()
                else:
                    return Response(
                        attachment_serializer.errors, status=status.HTTP_400_BAD_REQUEST
                    )

            return Response(job_serializer.data, status=status.HTTP_200_OK)

        else:
            return Response(job_serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def partial_update(self, request, *args, **kwargs):
        job_data, attachments_data = process_job_data(request=request)
        job = self.get_object()
        job_serializer = self.get_serializer(job, data=job_data, partial=True)
        if job_serializer.is_valid():

            job = job_serializer.save()
            for attachment_data in attachments_data:
                attachment_data["job"] = job.id
                attachment_serializer = AttachmentSerializer(data=attachment_data)
                if attachment_serializer.is_valid():
                    attachment_serializer.save()
                else:
                    return Response(
                        attachment_serializer.errors, status=status.HTTP_400_BAD_REQUEST
                    )

            return Response(job_serializer.data, status=status.HTTP_200_OK)

        else:
            return Response(job_serializer.errors, status=status.HTTP_400_BAD_REQUEST)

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
