import logging
import json
import dspy
from typing import List, Dict, Any, Optional
from backend.services.gcs import GCSService
from backend.models.project import Project
from backend.core.dynamic import DynamicSignatureFactory

logger = logging.getLogger(__name__)

class AgentOptimizer:
    def __init__(self, gcs_service: GCSService):
        self.gcs_service = gcs_service

    def compile(self, project: Project, train_data: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compile (optimize) a DSPy program.
        
        Args:
            project: Project model.
            train_data: List of training examples.
            config: Optimization config (metric, optimizer).
            
        Returns:
            Dictionary containing status and compiled artifact (or reference).
        """
        try:
            # 1. Setup Signature & Module
            Sig = DynamicSignatureFactory.create_signature(project.name, project.schema_definition)
            student = dspy.ChainOfThought(Sig)
            
            # 2. Setup Data
            if not train_data:
                raise ValueError("Training data cannot be empty.")

            input_keys = [f["name"] for f in project.schema_definition["inputs"]]
            output_keys = [f["name"] for f in project.schema_definition["outputs"]]
            
            examples = []
            for item in train_data:
                 # Ensure item contains all required keys
                if not all(k in item for k in input_keys + output_keys):
                    logger.warning(f"Skipping incomplete example: {item.keys()}")
                    continue

                ex = dspy.Example(**item).with_inputs(*input_keys)
                examples.append(ex)
            
            if not examples:
                raise ValueError("No valid examples found in training data.")
                
            # 3. Setup Metric (Exact Match by default)
            def simple_metric(gold, pred, trace=None):
                # Check all output fields
                for k in output_keys:
                    if str(getattr(gold, k, "")).strip() != str(getattr(pred, k, "")).strip():
                       return False
                return True
            
            # 4. Setup Teleprompter (Optimizer)
            optimizer_type = config.get("optimizer", "bootstrap_few_shot")
            
            if optimizer_type == "bootstrap_few_shot":
                from dspy.teleprompt import BootstrapFewShot
                teleprompter = BootstrapFewShot(metric=simple_metric, max_bootstrapped_demos=4, max_labeled_demos=4)
            elif optimizer_type == "mipro":
                from dspy.teleprompt import MIPRO
                teleprompter = MIPRO(metric=simple_metric)
            else:
                 logger.warning(f"Unknown optimizer {optimizer_type}, defaulting to BootstrapFewShot")
                 from dspy.teleprompt import BootstrapFewShot
                 teleprompter = BootstrapFewShot(metric=simple_metric)
                 
            # 5. Compile
            logger.info(f"Starting compilation for project {project.id} with {len(examples)} examples.")
            compiled_program = teleprompter.compile(student, trainset=examples)
            
            # Serialize
            # In a real scenario, we'd use proper caching or serialization.
            # For now, we return a representation.
            artifact = {
                "program": "compiled_state_placeholder",
                "optimizer": optimizer_type,
                "project_id": project.id
            }
            
            return {
                "status": "success",
                "compiled_program": artifact
            }
            
        except Exception as e:
            logger.error(f"Optimization failed for project {project.id}: {e}", exc_info=True)
            # Re-raise to let the caller handle the failure status
            raise RuntimeError(f"Optimization process failed: {e}")

    async def save_compiled_artifact(self, project_id: str, artifact: Dict[str, Any]) -> str:
        """Save artifact to GCS."""
        content = json.dumps(artifact)
        filename = f"artifacts/{project_id}/compiled_latest.json"
        
        url = await self.gcs_service.upload_file(filename, content.encode("utf-8"), content_type="application/json")
        return url
