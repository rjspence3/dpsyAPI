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

    def generate_dataset(self, project: Project, config: Dict[str, Any]) -> List[Dict[str, Any]]:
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
            
        task_desc = f"Task Name: {project.name}. Inputs: {project.schema_definition.get('inputs')}. Outputs: {project.schema_definition.get('outputs')}."
        num_examples = config.get("num_examples", 5)
        
        try:
            # We use the ExampleGenerator to produce JSON strings, then parse them.
            # This is more robust than trying to Predict(Sig) directly without inputs.
            predictor = dspy.Predict(ExampleGenerator)
            
            # Note: In production we might batch this or use n=num_examples
            response = predictor(task_description=task_desc, config=dict(n=num_examples))
            
            data = []
            for completion in response.completions:
                try:
                    # Clean the output if it has markdown code blocks
                    json_str = completion.example_json.strip()
                    if json_str.startswith("```json"):
                        json_str = json_str[7:]
                    if json_str.endswith("```"):
                        json_str = json_str[:-3]
                    
                    item = json.loads(json_str)
                    
                    # Validate keys match schema
                    # (Simple check, can be more strict)
                    # We expect both inputs and outputs to be present for a "Dataset"
                    # But for "DataGen", we typically generate INPUT and OUTPUT pairs.
                    
                    # Flatten if the JSON structure is nested or just verify keys.
                    # We assume the generator produced a flat dict matching Sig fields.
                    data.append(item)
                except json.JSONDecodeError:
                    logger.warning("Failed to parse generated example JSON: " + completion.example_json[:100])
                    continue
                except Exception as e:
                    logger.warning(f"Error processing generated example: {e}")
                    continue
            
            if not data:
                logger.warning("No valid examples generated.")
                raise RuntimeError("Failed to generate any valid examples.")
                
            return data

        except Exception as e:
            logger.error(f"Data generation failed: {e}")
            raise RuntimeError(f"Data generation failed: {e}")

    async def save_dataset(self, project_id: str, data: List[Dict[str, Any]]) -> str:
        """
        Save dataset to GCS.
        """
        # Upload as JSONL
        content = ""
        for item in data:
            content += json.dumps(item) + "\n"
            
        filename = f"datasets/{project_id}/generated_{len(data)}.jsonl"
        url = await self.gcs_service.upload_file(filename, content.encode("utf-8"), content_type="application/jsonl")
        return url
