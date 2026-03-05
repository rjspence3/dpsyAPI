import pytest
import json
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from backend.core.generator import DataGenerator
from backend.models.project import Project
from backend.services.gcs import GCSService


class TestDataGenerator:

    @pytest.fixture
    def mock_gcs(self):
        return Mock(spec=GCSService)

    @pytest.fixture
    def generator(self, mock_gcs):
        return DataGenerator(gcs_service=mock_gcs)

    def test_initialization(self, generator):
        assert generator.gcs_service is not None

    @patch("dspy.Signature")
    def test_generate_examples_success(self, mock_dspy_sig, generator):
        project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k",
            schema_definition={
                "inputs": [{"name": "q", "type": "str", "desc": "Question"}],
                "outputs": [{"name": "a", "type": "str", "desc": "Answer"}],
            },
            created_at='2024-01-01', updated_at='2024-01-01',
        )

        config = {"teacher_model": "gpt-4", "num_examples": 3}

        with patch("backend.core.generator.dspy.Predict") as mock_predict:
            mock_instance = mock_predict.return_value

            responses = [
                MagicMock(example_json=json.dumps({"q": "Q1", "a": "A1"})),
                MagicMock(example_json=json.dumps({"q": "Q2", "a": "A2"})),
                MagicMock(example_json=json.dumps({"q": "Q3", "a": "A3"})),
            ]
            mock_instance.side_effect = responses

            examples = generator.generate_dataset(project, config)

            assert len(examples) == 3
            assert examples[0]["q"] == "Q1"
            assert examples[1]["a"] == "A2"
            assert mock_instance.call_count == 3

    @patch("dspy.Signature")
    def test_num_examples_capped_at_max(self, mock_dspy_sig, generator):
        project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k",
            schema_definition={
                "inputs": [{"name": "q", "type": "str", "desc": "Question"}],
                "outputs": [{"name": "a", "type": "str", "desc": "Answer"}],
            },
            created_at='2024-01-01', updated_at='2024-01-01',
        )

        config = {"num_examples": 99999}

        with patch("backend.core.generator.dspy.Predict") as mock_predict:
            mock_instance = mock_predict.return_value
            mock_instance.side_effect = RuntimeError("Should not generate 99999")

            with pytest.raises(RuntimeError):
                generator.generate_dataset(project, config)

            assert mock_instance.call_count <= 500

    @pytest.mark.asyncio
    async def test_save_dataset_to_gcs(self, generator, mock_gcs):
        examples = [{"q": "1", "a": "1"}, {"q": "2", "a": "2"}]
        project_id = "p1"

        mock_gcs.upload_file = AsyncMock()
        await generator.save_dataset(project_id, examples)

        mock_gcs.upload_file.assert_called_once()
        args = mock_gcs.upload_file.call_args
        assert f"datasets/{project_id}" in args[0][0]

        content = args[0][1].decode("utf-8")
        lines = content.strip().split("\n")
        assert len(lines) == 2
        assert json.loads(lines[0]) == {"q": "1", "a": "1"}
        assert json.loads(lines[1]) == {"q": "2", "a": "2"}
