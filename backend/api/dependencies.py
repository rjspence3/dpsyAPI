from backend.services.firestore import FirestoreService
from backend.services.gcs import GCSService
from backend.services.cloud_tasks import CloudTasksService
from backend.core.config import settings

_firestore_service: FirestoreService | None = None
_gcs_service: GCSService | None = None
_cloud_tasks_service: CloudTasksService | None = None
_cloud_tasks_initialized: bool = False


def get_firestore_service() -> FirestoreService:
    global _firestore_service
    if _firestore_service is None:
        _firestore_service = FirestoreService()
    return _firestore_service


def get_gcs_service() -> GCSService:
    global _gcs_service
    if _gcs_service is None:
        _gcs_service = GCSService(bucket_name=settings.GCS_BUCKET_NAME)
    return _gcs_service


def get_cloud_tasks_service() -> CloudTasksService | None:
    global _cloud_tasks_service, _cloud_tasks_initialized
    if not _cloud_tasks_initialized:
        _cloud_tasks_initialized = True
        if settings.CLOUD_TASKS_QUEUE:
            _cloud_tasks_service = CloudTasksService()
    return _cloud_tasks_service


def reset_services():
    global _firestore_service, _gcs_service, _cloud_tasks_service, _cloud_tasks_initialized
    _firestore_service = None
    _gcs_service = None
    _cloud_tasks_service = None
    _cloud_tasks_initialized = False
