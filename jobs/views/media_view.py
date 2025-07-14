import os

import oss2
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from jobs.models import Media
from jobs.serializers.media_serializer import (
    ConfirmUploadSerializer,
    GenerateSignedURLSerializer,
)
from jobs.utils.oss_utility import generate_presigned_upload_url
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.utils import clean_error_message


class MediaViewSet(viewsets.ViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["post"], url_path="generate-signed-url")
    def generate_signed_url(self, request):
        """
        Generate a pre-signed OSS URL for direct file uploads.
        """
        try:
            serializer = GenerateSignedURLSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            file_name = serializer.validated_data["file_name"]
            content_type = serializer.validated_data["content_type"]

            signed_url, oss_object_key, full_url = generate_presigned_upload_url(
                file_name, content_type
            )

            return Response(
                {
                    "signed_url": signed_url,
                    "oss_object_key": oss_object_key,
                    "expire_in_seconds": 3600,
                    "full_url": full_url,
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="verify-upload")
    def verify_upload(self, request):
        with transaction.atomic():
            try:
                """
                Verify that an uploaded file exists in OSS and save attachment metadata.
                """
                serializer = ConfirmUploadSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                validated_data = serializer.validated_data

                oss_object_key = validated_data.get("oss_object_key")

                # Verify file exists in OSS
                auth = oss2.Auth(
                    os.getenv("ALI_OSS_ACCESS_KEY_ID"),
                    os.getenv("ALI_OSS_ACCESS_KEY_SECRET"),
                )
                bucket = oss2.Bucket(
                    auth,
                    os.getenv("ALI_OSS_ENDPOINT"),
                    os.getenv("ALI_OSS_BUCKET_NAME"),
                )

                try:
                    file_info = bucket.get_object_meta(oss_object_key)
                except oss2.exceptions.NoSuchKey:
                    return Response(
                        {"error": "File not found in OSS"},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                validated_data["metadata"] = {
                    "file_size": file_info.content_length,
                    "content_type": file_info.headers.get("Content-Type"),
                }

                if not validated_data.get("media"):
                    validated_data["media"] = (
                        f"{os.getenv('ALI_OSS_ENDPOINT')}{oss_object_key}"
                    )

                if (
                    not validated_data.get("upload_by")
                    and request.user.is_authenticated
                ):
                    validated_data["upload_by"] = request.user

                media = Media.objects.create(**validated_data)

                return Response(
                    ConfirmUploadSerializer(media).data, status=status.HTTP_201_CREATED
                )
            except Exception as e:
                transaction.set_rollback(True)
                err_message = clean_error_message(str(e))
                return Response(
                    {"error": f"{err_message}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
