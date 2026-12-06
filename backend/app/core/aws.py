"""One boto3 session for the backend: profile, static keys (local dev), or the IAM role (on AWS)."""
from functools import lru_cache

import boto3

from app.core.config import settings


@lru_cache
def session() -> boto3.Session:
    secret = settings.aws_secret_access_key
    return boto3.Session(
        profile_name=settings.aws_profile or None,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=secret.get_secret_value() if secret else None,
        region_name=settings.aws_region,
    )
