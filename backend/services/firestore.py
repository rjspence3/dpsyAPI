import hashlib
import secrets
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, List, Any, Tuple
from google.cloud import firestore
from google.cloud.firestore import AsyncClient

from backend.models.project import Project, ProjectCreate
from backend.models.job import Job, JobCreate, JobStatus
from backend.core.dynamic import DynamicSignatureFactory, SchemaValidationError
from backend.core.config import settings
from backend.core.timeouts import with_timeout, FIRESTORE_TIMEOUT

logger = logging.getLogger(__name__)


class InsufficientCreditsError(Exception):
    pass


class FirestoreService:
    def __init__(self, client: Optional[AsyncClient] = None):
        self.db = client if client else AsyncClient()
        self.users_ref = self.db.collection('users')
        self.projects_ref = self.db.collection('projects')

    @staticmethod
    def _hash_api_key(api_key: str) -> str:
        return hashlib.sha256(api_key.encode()).hexdigest()

    async def create_user(self, uid: str, email: str) -> None:
        doc_ref = self.users_ref.document(uid)
        now = datetime.now(timezone.utc)
        await with_timeout(
            doc_ref.set({
                'uid': uid,
                'email': email,
                'credits_balance': settings.DEFAULT_USER_CREDITS,
                'created_at': now,
                'updated_at': now,
            }, merge=True),
            FIRESTORE_TIMEOUT,
            "create_user",
        )
        logger.info(f"User {uid} created/updated.")

    async def get_user(self, uid: str) -> Optional[Dict[str, Any]]:
        doc = await with_timeout(
            self.users_ref.document(uid).get(),
            FIRESTORE_TIMEOUT,
            "get_user",
        )
        if doc.exists:
            return doc.to_dict()
        return None

    async def deduct_credits(self, uid: str, amount: int) -> int:
        doc_ref = self.users_ref.document(uid)

        @firestore.transactional
        async def update_balance_in_transaction(transaction, doc_ref):
            snapshot = await doc_ref.get(transaction=transaction)
            if not snapshot.exists:
                raise ValueError(f"User {uid} not found")

            data = snapshot.to_dict()
            current_balance = data.get('credits_balance', 0)

            if current_balance < amount:
                raise InsufficientCreditsError(
                    f"Insufficient credits. Required: {amount}, Available: {current_balance}"
                )

            new_balance = current_balance - amount
            transaction.update(doc_ref, {
                'credits_balance': new_balance,
                'updated_at': datetime.now(timezone.utc),
            })
            return new_balance

        try:
            transaction = self.db.transaction()
            new_balance = await update_balance_in_transaction(transaction, doc_ref)
            return new_balance
        except Exception:
            logger.error(f"Transaction failed for user {uid}", exc_info=True)
            raise

    async def create_project(self, owner_uid: str, data: ProjectCreate) -> Tuple[Project, str]:
        try:
            DynamicSignatureFactory.validate_schema(data.schema_definition)
        except SchemaValidationError:
            raise

        api_key_suffix = secrets.token_hex(settings.PROJECT_ID_LENGTH)
        plaintext_key = f"{settings.PROJECT_API_KEY_PREFIX}{api_key_suffix}"
        hashed_key = self._hash_api_key(plaintext_key)

        project_id = self.projects_ref.document().id

        now = datetime.now(timezone.utc)
        project = Project(
            id=project_id,
            owner_uid=owner_uid,
            name=data.name,
            api_key=hashed_key,
            schema_definition=data.schema_definition,
            created_at=now,
            updated_at=now,
        )

        await with_timeout(
            self.projects_ref.document(project_id).set(project.model_dump()),
            FIRESTORE_TIMEOUT,
            "create_project",
        )
        return project, plaintext_key

    async def get_project_by_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        hashed = self._hash_api_key(api_key)
        query = self.projects_ref.where('api_key', '==', hashed).limit(1)
        docs = await with_timeout(query.get(), FIRESTORE_TIMEOUT, "get_project_by_api_key")
        if not docs:
            return None
        return docs[0].to_dict()

    async def create_job(self, project_id: str, data: JobCreate) -> Job:
        job_ref = self.projects_ref.document(project_id).collection('jobs').document()
        job_id = job_ref.id

        now = datetime.now(timezone.utc)
        job = Job(
            id=job_id,
            project_id=project_id,
            type=data.type,
            status=JobStatus.QUEUED,
            config=data.config,
            created_at=now,
        )

        await with_timeout(job_ref.set(job.model_dump()), FIRESTORE_TIMEOUT, "create_job")
        return job

    async def update_job_status(
        self,
        project_id: str,
        job_id: str,
        status: JobStatus,
        result: Optional[Dict] = None,
        error: str = None,
    ):
        job_ref = self.projects_ref.document(project_id).collection('jobs').document(job_id)

        @firestore.transactional
        async def _update(transaction):
            snapshot = await job_ref.get(transaction=transaction)
            if not snapshot.exists:
                raise ValueError(f"Job {job_id} not found")

            now = datetime.now(timezone.utc)
            updates = {'status': status, 'updated_at': now}

            if status == JobStatus.RUNNING:
                updates['started_at'] = now
            elif status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
                updates['completed_at'] = now

            if result:
                updates['result'] = result
            if error:
                updates['error'] = error

            transaction.update(job_ref, updates)

        try:
            transaction = self.db.transaction()
            await _update(transaction)
        except Exception:
            logger.error(f"Failed to update job {job_id} status", exc_info=True)
            raise

    async def get_project(self, project_id: str) -> Optional[Project]:
        doc = await with_timeout(
            self.projects_ref.document(project_id).get(),
            FIRESTORE_TIMEOUT,
            "get_project",
        )
        if doc.exists:
            return Project(**doc.to_dict())
        return None

    async def list_projects(self, owner_uid: str, limit: int = None, offset: int = 0) -> List[Project]:
        if limit is None:
            limit = settings.DEFAULT_PAGINATION_LIMIT
        limit = min(limit, settings.MAX_PAGINATION_LIMIT)

        query = self.projects_ref.where('owner_uid', '==', owner_uid).limit(limit).offset(offset)
        docs = await with_timeout(query.get(), FIRESTORE_TIMEOUT, "list_projects")
        return [Project(**doc.to_dict()) for doc in docs]

    async def list_jobs(self, project_id: str, limit: int = None, offset: int = 0) -> List[Job]:
        if limit is None:
            limit = settings.DEFAULT_PAGINATION_LIMIT
        limit = min(limit, settings.MAX_PAGINATION_LIMIT)

        query = self.projects_ref.document(project_id).collection('jobs').limit(limit).offset(offset)
        docs = await with_timeout(query.get(), FIRESTORE_TIMEOUT, "list_jobs")
        return [Job(**doc.to_dict()) for doc in docs]

    async def get_job(self, project_id: str, job_id: str) -> Optional[Job]:
        doc = await with_timeout(
            self.projects_ref.document(project_id).collection('jobs').document(job_id).get(),
            FIRESTORE_TIMEOUT,
            "get_job",
        )
        if doc.exists:
            return Job(**doc.to_dict())
        return None

    async def recover_stuck_jobs(self, running_timeout_minutes: int = 30, queued_timeout_minutes: int = 10) -> int:
        now = datetime.now(timezone.utc)
        recovered = 0

        running_cutoff = now - timedelta(minutes=running_timeout_minutes)
        queued_cutoff = now - timedelta(minutes=queued_timeout_minutes)

        running_query = (
            self.db.collection_group('jobs')
            .where('status', '==', JobStatus.RUNNING.value)
            .where('started_at', '<', running_cutoff)
        )
        running_docs = await with_timeout(running_query.get(), FIRESTORE_TIMEOUT, "recover_running_jobs")
        for doc in running_docs:
            data = doc.to_dict()
            project_id = data.get('project_id', '')
            try:
                await self.update_job_status(
                    project_id, doc.id, JobStatus.FAILED,
                    error="Job timed out (stuck in RUNNING state)",
                )
                recovered += 1
                logger.warning(f"Recovered stuck RUNNING job {doc.id}")
            except Exception:
                logger.error(f"Failed to recover job {doc.id}", exc_info=True)

        queued_query = (
            self.db.collection_group('jobs')
            .where('status', '==', JobStatus.QUEUED.value)
            .where('created_at', '<', queued_cutoff)
        )
        queued_docs = await with_timeout(queued_query.get(), FIRESTORE_TIMEOUT, "recover_queued_jobs")
        for doc in queued_docs:
            data = doc.to_dict()
            project_id = data.get('project_id', '')
            try:
                await self.update_job_status(
                    project_id, doc.id, JobStatus.FAILED,
                    error="Job timed out (stuck in QUEUED state)",
                )
                recovered += 1
                logger.warning(f"Recovered stuck QUEUED job {doc.id}")
            except Exception:
                logger.error(f"Failed to recover job {doc.id}", exc_info=True)

        return recovered

    async def find_existing_job(self, project_id: str, client_request_id: str) -> Optional[Job]:
        query = (
            self.projects_ref.document(project_id)
            .collection('jobs')
            .where('client_request_id', '==', client_request_id)
            .where('status', 'in', [JobStatus.QUEUED.value, JobStatus.RUNNING.value])
            .limit(1)
        )
        docs = await with_timeout(query.get(), FIRESTORE_TIMEOUT, "find_existing_job")
        if docs:
            return Job(**docs[0].to_dict())
        return None
