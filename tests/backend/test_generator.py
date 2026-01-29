import pytest
from unittest.mock import Mock, patch, MagicMock
from backend.core.generator import DataGenerator
from backend.models.project import Project
from backend.services.gcs import GCSService

class TestDataGenerator:
    """Tests for DSPy Data Generator."""
    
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
        """Should generate examples using teacher model."""
        project = Project(
            id="p1", owner_uid="u1", name="Test", api_key="k", 
            schema_definition={
                "inputs": [{"name": "q", "type": "str", "desc": "Question"}],
                "outputs": [{"name": "a", "type": "str", "desc": "Answer"}]
            }, 
            created_at='2024-01-01', updated_at='2024-01-01'
        )
        
        # Configure Teacher config
        config = {"teacher_model": "gpt-4", "num_examples": 5}
        
        with patch("backend.core.generator.dspy.Predict") as mock_predict:
            # Mock the return value of the predictor chain
            mock_instance = mock_predict.return_value
            
            # The new implementation expects completions to have 'example_json' attribute
            # which is a JSON string.
            import json
            ex1 = json.dumps({"q": "Q1", "a": "A1"})
            ex2 = json.dumps({"q": "Q2", "a": "A2"})
            
            mock_instance.return_value = MagicMock(completions=[
                MagicMock(example_json=ex1), 
                MagicMock(example_json=ex2)
            ])
            # Also mock calling the instance to return itself or the result
            mock_instance.side_effect = None 
            
            examples = generator.generate_dataset(project, config)
            
            assert len(examples) == 2
            assert examples[0]["q"] == "Q1"
            assert examples[0]["a"] == "A1"

    @pytest.mark.asyncio
    async def test_save_dataset_to_gcs(self, generator, mock_gcs):
        """Should upload generated dataset to GCS."""
        examples = [{"q": "1", "a": "1"}]
        project_id = "p1"
        
        await generator.save_dataset(project_id, examples)
        
        mock_gcs.upload_file.assert_called_once()
        args = mock_gcs.upload_file.call_args
        assert f"datasets/{project_id}" in args[0][0] # path check
