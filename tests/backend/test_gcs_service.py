import pytest
import datetime
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from backend.services.gcs import GCSService


async def passthrough_timeout(coro, timeout, name):
    return await coro


@pytest.mark.asyncio
class TestGCSService:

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
        return GCSService(bucket_name="test-bucket", client=mock_storage_client)

    @patch("backend.services.gcs.with_timeout", passthrough_timeout)
    async def test_upload_file_returns_blob_path(self, service, mock_storage_client):
        content = b"test content"
        blob = mock_storage_client.bucket.return_value.blob.return_value

        path = await service.upload_file("file.txt", content, content_type="text/plain")

        blob.upload_from_string.assert_called_with(content, content_type="text/plain")
        assert path == "file.txt"

    @patch("backend.services.gcs.with_timeout", passthrough_timeout)
    async def test_generate_signed_url(self, service, mock_storage_client):
        blob = mock_storage_client.bucket.return_value.blob.return_value
        blob.generate_signed_url.return_value = "https://signed_url"

        url = await service.generate_signed_url("file.txt", expiration_mins=15)

        blob.generate_signed_url.assert_called()
        call_kwargs = blob.generate_signed_url.call_args[1]
        assert call_kwargs['version'] == 'v4'
        assert url == "https://signed_url"

    @patch("backend.services.gcs.with_timeout", passthrough_timeout)
    async def test_download_file(self, service, mock_storage_client):
        blob = mock_storage_client.bucket.return_value.blob.return_value
        blob.download_as_bytes.return_value = b"content"

        content = await service.download_file("file.txt")
        assert content == b"content"

    @patch("backend.services.gcs.with_timeout", passthrough_timeout)
    async def test_delete_file(self, service, mock_storage_client):
        blob = mock_storage_client.bucket.return_value.blob.return_value

        await service.delete_file("file.txt")
        blob.delete.assert_called_once()

    async def test_upload_uses_asyncio_to_thread(self, service, mock_storage_client):
        blob = mock_storage_client.bucket.return_value.blob.return_value

        with patch("backend.services.gcs.asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread, \
             patch("backend.services.gcs.with_timeout", passthrough_timeout):
            mock_to_thread.return_value = "file.txt"
            await service.upload_file("file.txt", b"data")
            mock_to_thread.assert_called_once()
