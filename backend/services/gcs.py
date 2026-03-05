import asyncio
import datetime
from typing import Optional
from google.cloud import storage
import logging

from backend.core.timeouts import with_timeout, GCS_UPLOAD_TIMEOUT, GCS_DOWNLOAD_TIMEOUT

logger = logging.getLogger(__name__)


class GCSService:
    def __init__(self, bucket_name: str, client: Optional[storage.Client] = None):
        self.bucket_name = bucket_name
        self.client = client if client else storage.Client()
        self.bucket = self.client.bucket(self.bucket_name)

    async def upload_file(self, destination_blob_name: str, content: bytes, content_type: str = "application/octet-stream") -> str:
        blob = self.bucket.blob(destination_blob_name)

        def _upload():
            blob.upload_from_string(content, content_type=content_type)
            return destination_blob_name

        return await with_timeout(
            asyncio.to_thread(_upload),
            GCS_UPLOAD_TIMEOUT,
            "gcs_upload_file",
        )

    async def generate_signed_url(self, blob_name: str, expiration_mins: int = 15) -> str:
        blob = self.bucket.blob(blob_name)

        def _sign():
            return blob.generate_signed_url(
                version="v4",
                expiration=datetime.timedelta(minutes=expiration_mins),
                method="GET",
            )

        return await with_timeout(
            asyncio.to_thread(_sign),
            GCS_DOWNLOAD_TIMEOUT,
            "gcs_generate_signed_url",
        )

    async def download_file(self, blob_name: str) -> bytes:
        blob = self.bucket.blob(blob_name)
        return await with_timeout(
            asyncio.to_thread(blob.download_as_bytes),
            GCS_DOWNLOAD_TIMEOUT,
            "gcs_download_file",
        )

    async def check_bucket(self) -> bool:
        def _check():
            return self.bucket.exists()

        return await asyncio.to_thread(_check)

    async def delete_file(self, blob_name: str):
        blob = self.bucket.blob(blob_name)
        await with_timeout(
            asyncio.to_thread(blob.delete),
            GCS_DOWNLOAD_TIMEOUT,
            "gcs_delete_file",
        )
