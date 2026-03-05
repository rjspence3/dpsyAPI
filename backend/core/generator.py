import logging
import json
import dspy
from typing import List, Dict, Any
from backend.services.gcs import GCSService
from backend.models.project import Project
from backend.core.dynamic import DynamicSignatureFactory

logger = logging.getLogger(__name__)

class DataGenerator:
    def __init__(self, gcs_service: GCSService):
        self.gcs_service = gcs_service

    def generate_dataset(self, project: Project, config: Dict[str, Any], progress_callback=None) -> List[Dict[str, Any]]:
        """
        Generate synthetic examples for the project.
        
        Args:
            project: Project model.
            config: Generation config (teacher model, n examples).
            
        Returns:
            List of generated examples (dicts).
        """
        # 1. Setup Signature
        try:
            Sig = DynamicSignatureFactory.create_signature(project.name, project.schema_definition)
        except Exception as e:
            logger.error(f"Failed to create signature for project {project.id}: {e}")
            raise ValueError(f"Invalid schema definition: {e}")
        
        # 2. Configure LM (Teacher)
        # Using global DSPy configuration set in main.py
        
        # 3. Generate Data
        class ExampleGenerator(dspy.Signature):
            """Generate a diverse example for the given task description."""
            task_description = dspy.InputField(desc="Description of the task schema")
            example_json = dspy.OutputField(desc="JSON string of a single example matching the schema")
            
        from backend.core.config import settings
        task_desc = f"Task Name: {project.name}. Inputs: {project.schema_definition.get('inputs')}. Outputs: {project.schema_definition.get('outputs')}."
        num_examples = min(config.get("num_examples", 5), settings.MAX_NUM_EXAMPLES)
        
        try:
            predictor = dspy.Predict(ExampleGenerator)

            data = []
            for i in range(num_examples):
                try:
                    response = predictor(
                        task_description=f"{task_desc} Generate example {i+1} of {num_examples}. Be diverse."
                    )

                    json_str = response.example_json.strip()
                    if json_str.startswith("```json"):
                        json_str = json_str[7:]
                    if json_str.startswith("```"):
                        json_str = json_str[3:]
                    if json_str.endswith("```"):
                        json_str = json_str[:-3]

                    item = json.loads(json_str.strip())
                    data.append(item)

                    if progress_callback:
                        progress_callback(i + 1, num_examples)

                except json.JSONDecodeError as exc:
                    logger.warning(f"Failed to parse generated example {i+1}: {exc}")
                    continue
                except Exception as exc:
                    logger.warning(f"Error generating example {i+1}: {exc}")
                    continue

            if not data:
                raise RuntimeError("Failed to generate any valid examples.")

            return data

        except RuntimeError:
            raise
        except Exception as e:
            logger.error(f"Data generation failed: {e}")
            raise RuntimeError(f"Data generation failed: {e}")

    async def save_dataset(self, project_id: str, data: List[Dict[str, Any]]) -> str:
        """
        Save dataset to GCS.
        """
        content = "\n".join(json.dumps(item) for item in data) + "\n"
            
        filename = f"datasets/{project_id}/generated_{len(data)}.jsonl"
        url = await self.gcs_service.upload_file(filename, content.encode("utf-8"), content_type="application/jsonl")
        return url
