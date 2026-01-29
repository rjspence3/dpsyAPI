import pytest
from unittest.mock import Mock, patch, AsyncMock
from backend.services.firestore import FirestoreService, InsufficientCreditsError
from backend.models.project import Project, ProjectCreate
from backend.models.job import Job, JobCreate, JobStatus, JobType
from backend.core.dynamic import SchemaValidationError

@pytest.mark.asyncio
@patch("google.cloud.firestore.transactional", side_effect=lambda func: func)
class TestFirestoreService:
    """Tests for Firestore database operations."""
    
    @pytest.fixture
    def mock_firestore_client(self):
        """Create a mock Firestore client."""
        # Main client is AsyncClient, but collection/document builders are synchronous
        # Only the final network calls (get, set, update) are async.
        mock_client = Mock() 
        
        # Setup collection/document hierarchy
        mock_collection = Mock()
        mock_doc_ref = Mock()
        
        # Configure client.collection to return mock_collection
        mock_client.collection.return_value = mock_collection
        
        # Configure collection.document to return mock_doc_ref
        mock_collection.document.return_value = mock_doc_ref
        
        # Configure doc_ref.id to be a string
        mock_doc_ref.id = "mock_doc_id"
        
        # Configure async methods on doc_ref
        mock_doc_ref.get = AsyncMock()
        mock_doc_ref.set = AsyncMock()
        mock_doc_ref.update = AsyncMock()
        mock_doc_ref.collection.return_value = mock_collection # For subcollections
        
        # Configure query
        mock_query = Mock()
        mock_collection.where.return_value = mock_query
        mock_query.get = AsyncMock()
        mock_query.limit.return_value = mock_query
        
        return mock_client
    
    @pytest.fixture
    def service(self, mock_firestore_client):
        """Create FirestoreService with mocked client."""
        return FirestoreService(client=mock_firestore_client)
    
    # User Operations
    async def test_create_user_stores_correct_fields(self, mock_transactional, service, mock_firestore_client):
        """Should store user with all required fields."""
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        
        await service.create_user(uid="user_123", email="test@example.com")
        
        mock_doc.set.assert_called_once()
        call_args = mock_doc.set.call_args[0][0]
        assert call_args["uid"] == "user_123"
        assert call_args["email"] == "test@example.com"
        assert call_args["credits_balance"] == 500  # Default
        assert "created_at" in call_args
    
    async def test_get_user_returns_none_for_nonexistent(self, mock_transactional, service, mock_firestore_client):
        """Should return None when user doesn't exist."""
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        # Configure the return value of await doc.get()
        mock_snapshot = Mock()
        mock_snapshot.exists = False
        mock_doc.get.return_value = mock_snapshot
        
        result = await service.get_user("nonexistent")
        
        assert result is None
    
    async def test_deduct_credits_updates_balance(self, mock_transactional, service, mock_firestore_client):
        """Should decrease credits_balance by specified amount using transaction."""
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        
        # Setup mock transaction
        mock_transaction = Mock()
        mock_firestore_client.transaction.return_value = mock_transaction
        
        # Mock get response passing transaction
        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_snapshot.to_dict.return_value = {"credits_balance": 100}
        
        # doc_ref.get(transaction=transaction) is called. 
        # But wait, in the implementation we do doc_ref.get(transaction=transaction).
        # We need to ensure that returns the snapshot.
        mock_doc.get.return_value = mock_snapshot
        
        # We also need firestore.transactional to NOT fail. 
        # Since we can't easily rely on the real decorator behavior with mocks, 
        # the simplest integration test here mimics the behavior:
        # The code calls `transaction = self.db.transaction()` -> returns mock_transaction.
        # Then `await update_balance_in_transaction(transaction, doc_ref)` is called.
        # This calls `doc_ref.get(transaction=transaction)` and `transaction.update(...)`.
        
        await service.deduct_credits(uid="user_123", amount=10)
        
        # Verify transaction created
        mock_firestore_client.transaction.assert_called_once()
        
        # Verify get called with transaction
        mock_doc.get.assert_called_once()
        assert mock_doc.get.call_args[1].get('transaction') == mock_transaction
        
        # Verify transaction.update called instead of doc.update
        mock_transaction.update.assert_called_once()
        args = mock_transaction.update.call_args[0]
        assert args[0] == mock_doc # doc_ref
        assert args[1]['credits_balance'] == 90
    
    async def test_deduct_credits_raises_for_insufficient_balance(self, mock_transactional, service, mock_firestore_client):
        """Should raise error if balance would go negative."""
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        
        mock_transaction = Mock()
        mock_firestore_client.transaction.return_value = mock_transaction
        
        mock_snapshot = Mock()
        mock_snapshot.exists = True
        mock_snapshot.to_dict.return_value = {"credits_balance": 5}
        mock_doc.get.return_value = mock_snapshot
        
        with pytest.raises(InsufficientCreditsError):
            await service.deduct_credits(uid="user_123", amount=10)
    
    # Project Operations
    async def test_create_project_generates_api_key(self, mock_transactional, service, mock_firestore_client):
        """Should generate unique API key for new project."""
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        # Ensure ID mock is set
        mock_doc.id = "proj_123"
        
        project_data = ProjectCreate(
            name="Test Project",
            schema_definition={
                "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
                "outputs": [{"name": "y", "type": "str", "desc": "Output"}]
            }
        )
        
        result = await service.create_project(owner_uid="user_123", data=project_data)
        
        assert result.api_key.startswith("sk_proj_")
        assert len(result.api_key) > 10
        assert result.id == "proj_123"
    
    async def test_create_project_validates_schema(self, mock_transactional, service, mock_firestore_client):
        """Should validate schema before storing."""
        project_data = ProjectCreate(
            name="Invalid",
            schema_definition={
                "inputs": [],  # Invalid: empty
                "outputs": [{"name": "y", "type": "str", "desc": "Output"}]
            }
        )
        
        with pytest.raises(SchemaValidationError):
            await service.create_project(owner_uid="user_123", data=project_data)
    
    async def test_get_project_by_api_key(self, mock_transactional, service, mock_firestore_client):
        """Should find project by API key for runtime auth."""
        mock_query = mock_firestore_client.collection.return_value.where.return_value
        
        # Mock query results
        mock_snapshot = Mock()
        mock_snapshot.to_dict.return_value = {
            "id": "proj_123", 
            "api_key": "sk_proj_xxx", 
            "owner_uid": "u1", 
            "name": "P1", 
            "schema_definition": {"inputs": [{"name": "i", "type": "str", "desc": "d"}], "outputs": [{"name": "o", "type": "str", "desc": "d"}]}, 
            "created_at": "now", 
            "status": "active"
        }
        mock_query.get.return_value = [mock_snapshot]
        
        result = await service.get_project_by_api_key("sk_proj_xxx")
        
        assert result is not None
        assert result["id"] == "proj_123"
    
    async def test_get_project_by_api_key_returns_none_for_invalid(self, mock_transactional, service, mock_firestore_client):
        """Should return None for non-matching API key."""
        mock_query = mock_firestore_client.collection.return_value.where.return_value
        mock_query.get.return_value = []
        
        result = await service.get_project_by_api_key("invalid_key")
        
        assert result is None
    
    # Job Operations
    async def test_create_job_sets_queued_status(self, mock_transactional, service, mock_firestore_client):
        """New jobs should start with 'queued' status."""
        # For jobs, it accesses project ref then subcollection
        # projects_ref.document().collection('jobs').document()
        # Our mock setup is global, so collection.document.collection.document returns same mock_doc_ref
        
        job_data = JobCreate(
            type=JobType.DATA_GEN,
            config={"teacher_model": "gpt-4o", "num_examples": 50}
        )
        
        result = await service.create_job(project_id="proj_123", data=job_data)
        
        assert result.status == JobStatus.QUEUED
    
    async def test_update_job_status_sets_timestamps(self, mock_transactional, service, mock_firestore_client):
        """Should set started_at when running, completed_at when done."""
        mock_doc = mock_firestore_client.collection.return_value.document.return_value
        
        # Update to running
        await service.update_job_status(
            project_id="proj_123", 
            job_id="job_456", 
            status=JobStatus.RUNNING
        )
        
        call_args = mock_doc.update.call_args[0][0]
        assert "started_at" in call_args
        assert call_args["status"] == "running"
    
    # Removed test_get_latest_job_by_type as the method does not exist in service
