import os

import oss2
import uuid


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

    ext = file_name.split(".")[-1]
    unique_filename = f"{os.getenv("ALI_OSS_BUCKET_NAME")}/{os.getenv("ALI_OSS_FOLDER")}{uuid.uuid4()}.{ext}"

    signed_url = bucket.sign_url(
        method="PUT",
        key=unique_filename,
        expires=expire_seconds,
        headers={"Content-Type": content_type},
    )

    return signed_url, unique_filename
