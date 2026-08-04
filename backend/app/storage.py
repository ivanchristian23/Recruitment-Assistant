import hashlib
from functools import lru_cache

import boto3
from botocore.client import BaseClient
from botocore.exceptions import ClientError

from .config import get_settings


@lru_cache
def client() -> BaseClient:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.object_storage_endpoint,
        aws_access_key_id=settings.object_storage_access_key,
        aws_secret_access_key=settings.object_storage_secret_key,
        region_name=settings.object_storage_region,
    )


def ensure_bucket() -> None:
    settings = get_settings()
    s3 = client()
    try:
        s3.head_bucket(Bucket=settings.object_storage_bucket)
    except ClientError as exc:
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        if error_code not in {"404", "NoSuchBucket", "NotFound"}:
            raise
        s3.create_bucket(Bucket=settings.object_storage_bucket)


def put_cv(key: str, content: bytes, content_type: str) -> str:
    settings = get_settings()
    ensure_bucket()
    request = {
        "Bucket": settings.object_storage_bucket,
        "Key": key,
        "Body": content,
        "ContentType": content_type,
    }
    if settings.object_storage_server_side_encryption:
        request["ServerSideEncryption"] = settings.object_storage_server_side_encryption
    client().put_object(
        **request,
    )
    return hashlib.sha256(content).hexdigest()


def get_cv(key: str) -> bytes:
    settings = get_settings()
    response = client().get_object(Bucket=settings.object_storage_bucket, Key=key)
    return response["Body"].read()
