import io

from minio import Minio

from app.config import settings

client = Minio(
    settings.minio_endpoint,
    access_key=settings.minio_access_key,
    secret_key=settings.minio_secret_key,
    secure=False,
)

def ensure_bucket():
    if not client.bucket_exists(settings.minio_bucket):
        client.make_bucket(settings.minio_bucket)

def upload_bytes(object_key: str, data: bytes, content_type: str):
    client.put_object(
        settings.minio_bucket,
        object_key,
        io.BytesIO(data),
        length=len(data),
        content_type=content_type,
    )

def get_bytes(object_key: str) -> tuple[bytes, str]:
    response = client.get_object(settings.minio_bucket, object_key)
    try:
        data = response.read()
        content_type = response.headers.get("Content-Type") or "application/octet-stream"
        return data, content_type
    finally:
        response.close()
        response.release_conn()

def presigned_url(object_key: str, expires_hours: int = 1) -> str:
    from datetime import timedelta
    return client.presigned_get_object(
        settings.minio_bucket, object_key, expires=timedelta(hours=expires_hours)
    )