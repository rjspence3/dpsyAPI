import pytest
import json
import asyncio
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from backend.core.runtime import RuntimeInvoker
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService


@pytest.mark.asyncio
class TestRuntimeInvoker:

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
        project = {
            "id": "p1", "name": "Test",
            "schema_definition": {
                "inputs": [{"name": "q", "type": "str", "desc": "Q"}],
                "outputs": [{"name": "a", "type": "str", "desc": "A"}],
            },
        }
        inputs = {"q": "Hello"}

        invoker.gcs.download_file = AsyncMock(side_effect=Exception("Not found"))

        with patch("dspy.Predict") as mock_predict:
            mock_module = mock_predict.return_value
            mock_module.return_value = MagicMock(a="World")

            result = await invoker.invoke(project, inputs)

            assert result["a"] == "World"
            mock_predict.assert_called()

    async def test_invoke_compiled_artifact(self, invoker):
        project = {
            "id": "p1", "name": "Test",
            "schema_definition": {
                "inputs": [{"name": "q", "type": "str", "desc": "Q"}],
                "outputs": [{"name": "a", "type": "str", "desc": "A"}],
            },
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

    async def test_gcs_error_logs_with_type_name(self, invoker):
        project = {
            "id": "p1", "name": "Test",
            "schema_definition": {
                "inputs": [{"name": "q", "type": "str", "desc": "Q"}],
                "outputs": [{"name": "a", "type": "str", "desc": "A"}],
            },
        }

        invoker.gcs.download_file = AsyncMock(side_effect=ConnectionError("network"))

        with patch("dspy.Predict") as mock_predict, \
             patch("backend.core.runtime.logger") as mock_logger:
            mock_module = mock_predict.return_value
            mock_module.return_value = MagicMock(a="fallback")

            await invoker.invoke(project, {"q": "test"})

            mock_logger.warning.assert_called_once()
            log_msg = mock_logger.warning.call_args[0][0]
            assert "ConnectionError" in log_msg

    async def test_prediction_timeout(self, invoker):
        project = {
            "id": "p1", "name": "Test",
            "schema_definition": {
                "inputs": [{"name": "q", "type": "str", "desc": "Q"}],
                "outputs": [{"name": "a", "type": "str", "desc": "A"}],
            },
        }

        invoker.gcs.download_file = AsyncMock(side_effect=Exception("Not found"))

        with patch("dspy.Predict") as mock_predict, \
             patch("backend.core.runtime.DSPY_PREDICT_TIMEOUT", 0.001):
            async def slow_predict(**kwargs):
                await asyncio.sleep(10)
                return MagicMock(a="late")

            mock_module = mock_predict.return_value
            mock_module.side_effect = lambda **kw: asyncio.get_event_loop().run_until_complete(asyncio.sleep(10))

            with patch("backend.core.runtime.asyncio.wait_for", side_effect=asyncio.TimeoutError):
                with pytest.raises(asyncio.TimeoutError):
                    await invoker.invoke(project, {"q": "test"})
