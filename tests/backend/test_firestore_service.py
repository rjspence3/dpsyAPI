import pytest
import hashlib
from unittest.mock import Mock, patch, AsyncMock
from backend.services.firestore import FirestoreService, InsufficientCreditsError
from backend.models.project import Project, ProjectCreate
from backend.models.job import Job, JobCreate, JobStatus, JobType
from backend.core.dynamic import SchemaValidationError


async def passthrough_timeout(coro, timeout, name):
    return await coro


@pytest.mark.asyncio
@patch("backend.services.firestore.with_timeout", passthrough_timeout)
@patch("google.cloud.firestore.transactional", side_effect=lambda func: func)
class TestFirestoreService:

    @pytest.fixture
    def mock_firestore_client(self):
        mock_client = Mock()
        mock_collection = Mock()
        mock_doc_ref = Mock()

        mock_client.collection.return_value = mock_collection
        mock_collection.document.return_value = mock_doc_ref
        mock_doc_ref.id = "mock_doc_id"
        mock_doc_ref.get = AsyncMock()
        mock_doc_ref.set = AsyncMock()
        mock_doc_ref.update = AsyncMock()
        mock_doc_ref.collection.return_value = mock_collection

        mock_query = Mock()
        mock_collection.where.return_value = mock_query
        mock_query.get = AsyncMock()
        mock_query.limit.return_value = mock_query
        mock_query.offset.return_value = mock_query
        mock_query.where.return_value = mock_query

        return mock_client

    @pytest.fixture
    def service(self, mock_firestore_client):
        return FirestoreService(client=mock_firestore_client)

    async def test_create_user_stores_correct_fields(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value

        await service.create_user(uid="user_123", email="test@example.com")

        mock_doc.set.assert_called_once()
        call_args = mock_doc.set.call_args[0][0]
        assert call_args["uid"] == "user_123"
        assert call_args["email"] == "test@example.com"
        assert call_args["credits_balance"] == 500
        assert "created_at" in call_args

    async def test_create_user_uses_timezone_aware_datetime(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value

        await service.create_user(uid="user_123", email="test@example.com")

        call_args = mock_doc.set.call_args[0][0]
        assert call_args["created_at"].tzinfo is not None

    async def test_get_user_returns_none_for_nonexistent(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_snapshot = Mock()
        mock_snapshot.exists = False
        mock_doc.get.return_value = mock_snapshot

        result = await service.get_user("nonexistent")
        assert result is None

    async def test_deduct_credits_updates_balance(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_transaction = Mock()
        mock_firestore_client.transaction.return_value = mock_transaction

        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_snapshot.to_dict.return_value = {"credits_balance": 100}
        mock_doc.get.return_value = mock_snapshot

        await service.deduct_credits(uid="user_123", amount=10)

        mock_firestore_client.transaction.assert_called_once()
        mock_doc.get.assert_called_once()
        assert mock_doc.get.call_args[1].get('transaction') == mock_transaction
        mock_transaction.update.assert_called_once()
        args = mock_transaction.update.call_args[0]
        assert args[0] == mock_doc
        assert args[1]['credits_balance'] == 90

    async def test_deduct_credits_raises_for_insufficient_balance(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_transaction = Mock()
        mock_firestore_client.transaction.return_value = mock_transaction

        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_snapshot.to_dict.return_value = {"credits_balance": 5}
        mock_doc.get.return_value = mock_snapshot

        with pytest.raises(InsufficientCreditsError):
            await service.deduct_credits(uid="user_123", amount=10)

    async def test_deduct_credits_preserves_traceback(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_transaction = Mock()
        mock_firestore_client.transaction.return_value = mock_transaction

        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_snapshot.to_dict.return_value = {"credits_balance": 5}
        mock_doc.get.return_value = mock_snapshot

        with pytest.raises(InsufficientCreditsError) as exc_info:
            await service.deduct_credits(uid="user_123", amount=10)
        assert exc_info.value.__traceback__ is not None

    async def test_create_project_returns_tuple(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_doc.id = "proj_123"

        project_data = ProjectCreate(
            name="Test Project",
            schema_definition={
                "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
                "outputs": [{"name": "y", "type": "str", "desc": "Output"}],
            },
        )

        result = await service.create_project(owner_uid="user_123", data=project_data)

        assert isinstance(result, tuple)
        assert len(result) == 2
        project, plaintext_key = result
        assert isinstance(project, Project)
        assert plaintext_key.startswith("sk_proj_")

    async def test_create_project_stores_hashed_key(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_doc.id = "proj_123"

        project_data = ProjectCreate(
            name="Test Project",
            schema_definition={
                "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
                "outputs": [{"name": "y", "type": "str", "desc": "Output"}],
            },
        )

        project, plaintext_key = await service.create_project(owner_uid="user_123", data=project_data)

        expected_hash = hashlib.sha256(plaintext_key.encode()).hexdigest()
        assert project.api_key == expected_hash
        assert project.api_key != plaintext_key

    async def test_create_project_validates_schema(self, mock_transactional, service, mock_firestore_client):
        project_data = ProjectCreate(
            name="Invalid",
            schema_definition={
                "inputs": [],
                "outputs": [{"name": "y", "type": "str", "desc": "Output"}],
            },
        )

        with pytest.raises(SchemaValidationError):
            await service.create_project(owner_uid="user_123", data=project_data)

    async def test_get_project_by_api_key_hashes_before_query(self, mock_transactional, service, mock_firestore_client):
        mock_collection = mock_firestore_client.collection.return_value
        mock_query = mock_collection.where.return_value

        mock_snapshot = Mock()
        mock_snapshot.to_dict.return_value = {"id": "proj_123", "api_key": "hashed"}
        mock_query.get.return_value = [mock_snapshot]

        plaintext = "sk_proj_test123"
        expected_hash = hashlib.sha256(plaintext.encode()).hexdigest()

        await service.get_project_by_api_key(plaintext)

        mock_collection.where.assert_called_with('api_key', '==', expected_hash)

    async def test_get_project_by_api_key_returns_none_for_invalid(self, mock_transactional, service, mock_firestore_client):
        mock_query = mock_firestore_client.collection.return_value.where.return_value
        mock_query.get.return_value = []

        result = await service.get_project_by_api_key("invalid_key")
        assert result is None

    async def test_create_job_sets_queued_status(self, mock_transactional, service, mock_firestore_client):
        job_data = JobCreate(
            type=JobType.DATA_GEN,
            config={"teacher_model": "gpt-4o", "num_examples": 50},
        )

        result = await service.create_job(project_id="proj_123", data=job_data)
        assert result.status == JobStatus.QUEUED

    async def test_update_job_status_is_transactional(self, mock_transactional, service, mock_firestore_client):
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        mock_transaction = Mock()
        mock_firestore_client.transaction.return_value = mock_transaction

        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_doc.get.return_value = mock_snapshot

        await service.update_job_status(
            project_id="proj_123",
            job_id="job_456",
            status=JobStatus.RUNNING,
        )

        mock_firestore_client.transaction.assert_called()

    async def test_list_projects_caps_pagination(self, mock_transactional, service, mock_firestore_client):
        mock_collection = mock_firestore_client.collection.return_value
        mock_query = mock_collection.where.return_value
        mock_query.get.return_value = []

        await service.list_projects(owner_uid="u1", limit=9999)

        limit_call = mock_query.limit.call_args[0][0]
        assert limit_call <= 100

    async def test_recover_stuck_jobs_marks_running_as_failed(self, mock_transactional, service, mock_firestore_client):
        from datetime import datetime, timedelta, timezone

        mock_doc = Mock()
        mock_doc.id = "stuck_job_1"
        mock_doc.to_dict.return_value = {
            "project_id": "proj_1",
            "status": "running",
            "started_at": datetime.now(timezone.utc) - timedelta(hours=1),
        }

        mock_cg_query = Mock()
        mock_firestore_client.collection_group.return_value = mock_cg_query
        mock_cg_query.where.return_value = mock_cg_query
        mock_cg_query.get = AsyncMock(side_effect=[[mock_doc], []])

        service.update_job_status = AsyncMock()

        recovered = await service.recover_stuck_jobs()
        assert recovered == 1
        service.update_job_status.assert_called_once()

    async def test_recover_stuck_jobs_returns_zero_when_none_stuck(self, mock_transactional, service, mock_firestore_client):
        mock_cg_query = Mock()
        mock_firestore_client.collection_group.return_value = mock_cg_query
        mock_cg_query.where.return_value = mock_cg_query
        mock_cg_query.get = AsyncMock(return_value=[])

        recovered = await service.recover_stuck_jobs()
        assert recovered == 0
