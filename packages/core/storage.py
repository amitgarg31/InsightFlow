import uuid
from io import BytesIO

import boto3
from botocore.client import Config

from packages.core.config import settings


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4"),
    )


def ensure_bucket() -> None:
    client = get_s3_client()
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except client.exceptions.ClientError:
        client.create_bucket(Bucket=settings.s3_bucket)


def upload_file(content: bytes, filename: str, content_type: str) -> str:
    ensure_bucket()
    key = f"{uuid.uuid4()}/{filename}"
    client = get_s3_client()
    client.put_object(
        Bucket=settings.s3_bucket,
        Key=key,
        Body=content,
        ContentType=content_type,
    )
    return key


def download_file(storage_key: str) -> bytes:
    client = get_s3_client()
    buffer = BytesIO()
    client.download_fileobj(settings.s3_bucket, storage_key, buffer)
    return buffer.getvalue()


def delete_file(storage_key: str) -> None:
    client = get_s3_client()
    client.delete_object(Bucket=settings.s3_bucket, Key=storage_key)
