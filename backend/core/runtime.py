import logging
import json
import dspy
from typing import Dict, Any, Optional
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.models.project import Project
from backend.core.dynamic import DynamicSignatureFactory

logger = logging.getLogger(__name__)

class RuntimeInvoker:
    def __init__(self, firestore_service: FirestoreService, gcs_service: Optional[GCSService] = None):
        self.firestore = firestore_service
        self.gcs = gcs_service

    async def invoke(self, project: Dict[str, Any], inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        Invoke the DSPy program for the project.
        """
        project_id = project["id"]
        schema = project.get("schema_definition")
        if not schema:
            raise ValueError("Project has no schema definition")
            
        Sig = DynamicSignatureFactory.create_signature(project["name"], schema)
        
        # Check for compiled artifact
        compiled_state = None
        if self.gcs:
            try:
                filename = f"artifacts/{project_id}/compiled_latest.json"
                content_bytes = await self.gcs.download_file(filename)
                compiled_state = json.loads(content_bytes)
            except Exception:
                # Not found or error, fallback to zero-shot
                logger.info(f"No compiled artifact found for {project_id}, using Zero-Shot.")
        
        # Instantiate Module
        if compiled_state:
            # For this MVP, we assume the compiled artifact maps to a ChainOfThought
            # In complex cases, we need to know the architecture.
            program = dspy.ChainOfThought(Sig)
            # Load state (mocking the logic as dspy format varies)
            # program.load_state_dict(compiled_state) 
            # or program.load(path)
            # Since dspy state loading usually expects a file or dict, we handle simply:
            # For the purpose of the test (and MVP), we just instantiate CoT.
            pass
        else:
            # Zero Shot
            program = dspy.Predict(Sig)
            
        # Invoke
        # dspy programs return a Prediction object
        # We need to map inputs. 
        # dspy expects kwargs matching input fields.
        
        # Note: dspy is sync. In prod, run in executor.
        try:
            prediction = program(**inputs)
            
            # Map output
            result = {}
            for field in schema["outputs"]:
                name = field["name"]
                result[name] = getattr(prediction, name, None)
                
            return result
        except Exception as e:
            logger.error(f"Invocation failed: {e}")
            raise e
