import pytest
import json
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from backend.core.runtime import RuntimeInvoker
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService

@pytest.mark.asyncio
class TestRuntimeInvoker:
    """Tests for Runtime Invocation logic."""
    
    @pytest.fixture
    def mock_firestore(self):
        return AsyncMock(spec=FirestoreService)
        
    @pytest.fixture
    def mock_gcs(self):
        return Mock(spec=GCSService)
    
    @pytest.fixture
    def invoker(self, mock_firestore, mock_gcs):
        return RuntimeInvoker(firestore_service=mock_firestore, gcs_service=mock_gcs)
        
    async def test_invoke_zero_shot_fallback(self, invoker):
        """Should use Predict(Signature) if no compiled artifact found."""
        project = {
            "id": "p1", "name": "Test", 
            "schema_definition": {"inputs": [{"name": "q", "type": "str", "desc": "Q"}], "outputs": [{"name": "a", "type": "str", "desc": "A"}]}
        }
        inputs = {"q": "Hello"}
        
        # Mock GCS returning None (no artifact)
        invoker.gcs.download_file = AsyncMock(side_effect=Exception("Not found"))
        
        with patch("dspy.Predict") as mock_predict:
            mock_module = mock_predict.return_value
            # configure module call return
            mock_module.return_value = MagicMock(a="World")
            
            result = await invoker.invoke(project, inputs)
            
            assert result["a"] == "World"
            # Should have laid out Predict using Sig
            mock_predict.assert_called()

    async def test_invoke_compiled_artifact(self, invoker):
        """Should load artifact and invoke."""
        project = {
            "id": "p1", "name": "Test",
            "schema_definition": {"inputs": [{"name": "q", "type": "str", "desc": "Q"}], "outputs": [{"name": "a", "type": "str", "desc": "A"}]}
        }
        inputs = {"q": "Hello"}

        artifact_json = json.dumps({"program_state": {"demos": []}, "optimizer": "bootstrap_few_shot"})
        invoker.gcs.download_file = AsyncMock(return_value=artifact_json.encode("utf-8"))

        with patch("dspy.ChainOfThought") as mock_cot:
            mock_module = mock_cot.return_value
            mock_module.return_value = MagicMock(a="Optimized World")
            mock_module.load_state = MagicMock()

            result = await invoker.invoke(project, inputs)

            invoker.gcs.download_file.assert_called()
            mock_module.load_state.assert_called_once_with({"demos": []})
            assert result["a"] == "Optimized World"
