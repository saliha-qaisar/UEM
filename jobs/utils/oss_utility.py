import os
import uuid

import oss2


def get_oss_bucket():
    auth = oss2.Auth(
        os.getenv("ALI_OSS_ACCESS_KEY_ID"), os.getenv("ALI_OSS_ACCESS_KEY_SECRET")
    )
    bucket = oss2.Bucket(
        auth, os.getenv("ALI_OSS_ENDPOINT"), os.getenv("ALI_OSS_BUCKET_NAME")
    )
    return bucket


def generate_presigned_upload_url(file_name, content_type, expire_seconds=3600):
    bucket = get_oss_bucket()

    document_types = [
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/csv",
        "text/plain",
    ]
    image_types = ["image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp"]
    folder = None
    if content_type in image_types:
        folder = os.getenv("ALI_OSS_ATTACHMENT_FOLDER")
    elif content_type in document_types:
        folder = os.getenv("ALI_OSS_DOCUMENT_FOLDER")
    else:
        raise Exception("Invalid file type")

    ext = file_name.split(".")[-1]
    unique_filename = (
        f"{os.getenv("ALI_OSS_BUCKET_NAME")}/{folder}/{uuid.uuid4()}.{ext}"
    )

    signed_url = bucket.sign_url(
        method="PUT",
        key=unique_filename,
        expires=expire_seconds,
        headers={"Content-Type": content_type},
    )
    signed_url = signed_url.replace("http://", "https://")
    full_url = f"https://{os.getenv("ALI_OSS_BUCKET_NAME")}.{os.getenv("ALI_OSS_ENDPOINT").replace('https://', '')}/{unique_filename}"

    return signed_url, unique_filename, full_url
