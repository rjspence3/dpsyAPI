import datetime
from typing import Optional, Any
from google.cloud import storage
import logging

logger = logging.getLogger(__name__)

class GCSService:
    def __init__(self, bucket_name: str, client: Optional[storage.Client] = None):
        """
        Initialize GCS Service.
        Args:
            bucket_name: Name of the GCS bucket.
            client: Optional storage.Client. If None, creates default.
        """
        self.bucket_name = bucket_name
        self.client = client if client else storage.Client()
        self.bucket = self.client.bucket(self.bucket_name)

    async def upload_file(self, destination_blob_name: str, content: bytes, content_type: str = "application/octet-stream") -> str:
        """
        Upload bytes to GCS.
        Returns:
            Public URL or GCS URI.
            (For this implementation, returning public_url if available, or gs:// path)
        """
        blob = self.bucket.blob(destination_blob_name)
        # Note: upload_from_string is blocking IO. In strict async, run in executor.
        # given this is a prototype/MVP, calling directly is acceptable but wrapping is better.
        # For simplicity in this step, calling directly.
        blob.upload_from_string(content, content_type=content_type)
        
        # Helper to get self-link or public link
        return blob.public_url

    async def generate_signed_url(self, blob_name: str, expiration_mins: int = 15) -> str:
        """Generate a V4 signed URL for temporary access."""
        blob = self.bucket.blob(blob_name)
        url = blob.generate_signed_url(
            version="v4",
            expiration=datetime.timedelta(minutes=expiration_mins),
            method="GET",
        )
        return url

    async def download_file(self, blob_name: str) -> bytes:
        """Download file as bytes."""
        blob = self.bucket.blob(blob_name)
        return blob.download_as_bytes()

    async def delete_file(self, blob_name: str):
        """Delete file."""
        blob = self.bucket.blob(blob_name)
        blob.delete()
