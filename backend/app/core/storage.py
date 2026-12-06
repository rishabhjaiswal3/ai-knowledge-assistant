"""PDF storage: local disk in dev, private S3 bucket in production (STORAGE_BACKEND)."""
import uuid
from functools import lru_cache
from pathlib import Path
import boto3
from app.core.config import settings


def object_key(org_id: uuid.UUID, document_id: uuid.UUID) -> str:
    return f"orgs/{org_id}/{document_id}.pdf"


@lru_cache
def _s3():

    secret = settings.aws_secret_access_key
    session = boto3.Session(
        profile_name=settings.aws_profile or None,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=secret.get_secret_value() if secret else None,
    )
    return session.client("s3", region_name=settings.aws_region)


def _local_path(key: str) -> Path:
    return settings.storage_dir / key


def save_pdf(org_id: uuid.UUID, document_id: uuid.UUID, data: bytes) -> str:
    key = object_key(org_id, document_id)
    if settings.storage_backend == "s3":
        _s3().put_object(
            Bucket=settings.s3_bucket,
            Key=key,
            Body=data,
            ContentType="application/pdf",
            ServerSideEncryption="AES256",
            Metadata={"org_id": str(org_id), "document_id": str(document_id)},
        )
    else:
        path = _local_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return key


def delete_pdf(org_id: uuid.UUID, document_id: uuid.UUID) -> None:
    key = object_key(org_id, document_id)
    if settings.storage_backend == "s3":
        _s3().delete_object(Bucket=settings.s3_bucket, Key=key)
    else:
        _local_path(key).unlink(missing_ok=True)
