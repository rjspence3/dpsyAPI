import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from backend.core.compiler import AgentOptimizer
from backend.models.project import Project
from backend.services.gcs import GCSService


class TestAgentOptimizer:

    @pytest.fixture
    def mock_gcs(self):
        return Mock(spec=GCSService)

    @pytest.fixture
    def optimizer(self, mock_gcs):
        return AgentOptimizer(gcs_service=mock_gcs)

    def test_initialization(self, optimizer):
        assert optimizer.gcs_service is not None

    def test_compile_success(self, optimizer):
        project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k",
            schema_definition={
                "inputs": [{"name": "i", "type": "str", "desc": "Input"}],
                "outputs": [{"name": "o", "type": "str", "desc": "Output"}],
            },
            created_at='2024-01-01', updated_at='2024-01-01',
        )
        train_data = [{"i": "1", "o": "1"}]
        config = {"optimizer": "bootstrap_few_shot", "metric": "exact_match"}

        with patch("dspy.teleprompt.BootstrapFewShot") as mock_bfs:
            mock_teleprompter = mock_bfs.return_value
            mock_compiled_program = MagicMock()
            mock_teleprompter.compile.return_value = mock_compiled_program

            result = optimizer.compile(project, train_data, config)

            assert result["status"] == "success"
            assert "compiled_program" in result
            mock_teleprompter.compile.assert_called()

    def test_unknown_optimizer_raises_value_error(self, optimizer):
        project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k",
            schema_definition={
                "inputs": [{"name": "i", "type": "str", "desc": "Input"}],
                "outputs": [{"name": "o", "type": "str", "desc": "Output"}],
            },
            created_at='2024-01-01', updated_at='2024-01-01',
        )
        train_data = [{"i": "1", "o": "1"}]
        config = {"optimizer": "nonexistent_optimizer"}

        with pytest.raises(RuntimeError, match="Unknown optimizer type"):
            optimizer.compile(project, train_data, config)

    @pytest.mark.asyncio
    async def test_save_artifact(self, optimizer, mock_gcs):
        compiled_json = {"program": "data"}
        project_id = "p1"

        await optimizer.save_compiled_artifact(project_id, compiled_json)

        mock_gcs.upload_file.assert_called_once()
        args = mock_gcs.upload_file.call_args
        assert f"artifacts/{project_id}" in args[0][0]
