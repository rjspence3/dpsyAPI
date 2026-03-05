import asyncio
import logging
import json
import dspy
from typing import Dict, Any, Optional
from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.models.project import Project
from backend.core.dynamic import DynamicSignatureFactory
from backend.core.timeouts import DSPY_PREDICT_TIMEOUT

logger = logging.getLogger(__name__)


class RuntimeInvoker:
    def __init__(self, firestore_service: FirestoreService, gcs_service: Optional[GCSService] = None):
        self.firestore = firestore_service
        self.gcs = gcs_service

    async def invoke(self, project: Dict[str, Any], inputs: Dict[str, Any]) -> Dict[str, Any]:
        project_id = project["id"]
        schema = project.get("schema_definition")
        if not schema:
            raise ValueError("Project has no schema definition")

        Sig = DynamicSignatureFactory.create_signature(project["name"], schema)

        compiled_state = None
        if self.gcs:
            try:
                filename = f"artifacts/{project_id}/compiled_latest.json"
                content_bytes = await self.gcs.download_file(filename)
                compiled_state = json.loads(content_bytes)
            except FileNotFoundError:
                logger.info(f"No compiled artifact found for {project_id}, using Zero-Shot.")
            except Exception as e:
                logger.warning(f"Error loading artifact for {project_id} ({type(e).__name__}): {e}")

        if compiled_state and "program_state" in compiled_state:
            program = dspy.ChainOfThought(Sig)
            program.load_state(compiled_state["program_state"])
        else:
            program = dspy.Predict(Sig)

        try:
            prediction = await asyncio.wait_for(
                asyncio.to_thread(program, **inputs),
                timeout=DSPY_PREDICT_TIMEOUT,
            )

            result = {}
            for field in schema["outputs"]:
                name = field["name"]
                result[name] = getattr(prediction, name, None)

            return result
        except asyncio.TimeoutError:
            logger.error(f"Prediction timed out for project {project_id} after {DSPY_PREDICT_TIMEOUT}s")
            raise
        except Exception as e:
            logger.error(f"Invocation failed for {project_id} ({type(e).__name__}): {e}")
            raise
