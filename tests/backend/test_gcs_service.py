import pytest
import datetime
from unittest.mock import Mock, patch, MagicMock
from backend.services.gcs import GCSService

@pytest.mark.asyncio
class TestGCSService:
    """Tests for Google Cloud Storage service."""
    
    @pytest.fixture
    def mock_storage_client(self):
        with patch('backend.services.gcs.storage.Client') as mock:
            client = mock.return_value
            bucket = MagicMock()
            client.bucket.return_value = bucket
            blob = MagicMock()
            bucket.blob.return_value = blob
            yield client
            
    @pytest.fixture
    def service(self, mock_storage_client):
        # We assume BUCKET_NAME is env var or arg
        return GCSService(bucket_name="test-bucket", client=mock_storage_client)

    async def test_upload_file_returns_public_url(self, service, mock_storage_client):
        """Should upload file and return its path/url."""
        content = b"test content"
        blob = mock_storage_client.bucket.return_value.blob.return_value
        blob.public_url = "https://gcs/file.txt"
        
        url = await service.upload_file("file.txt", content, content_type="text/plain")
        
        blob.upload_from_string.assert_called_with(content, content_type="text/plain")
        assert url == "https://gcs/file.txt"
        
    async def test_generate_signed_url(self, service, mock_storage_client):
        """Should generate signed URL for temporary access."""
        blob = mock_storage_client.bucket.return_value.blob.return_value
        blob.generate_signed_url.return_value = "https://signed_url"
        
        url = await service.generate_signed_url("file.txt", expiration_mins=15)
        
        blob.generate_signed_url.assert_called()
        call_kwargs = blob.generate_signed_url.call_args[1]
        assert call_kwargs['version'] == 'v4'
        assert call_kwargs['expiration'] is not None
        assert url == "https://signed_url"

    async def test_download_file(self, service, mock_storage_client):
        """Should download content as bytes."""
        blob = mock_storage_client.bucket.return_value.blob.return_value
        blob.download_as_bytes.return_value = b"content"
        
        content = await service.download_file("file.txt")
        
        assert content == b"content"

    async def test_delete_file(self, service, mock_storage_client):
        """Should delete file from bucket."""
        blob = mock_storage_client.bucket.return_value.blob.return_value
        
        await service.delete_file("file.txt")
        
        blob.delete.assert_called_once()
