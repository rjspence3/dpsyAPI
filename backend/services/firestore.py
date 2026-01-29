import secrets
import logging
from datetime import datetime
from typing import Optional, Dict, List, Any
from google.cloud import firestore
from google.cloud.firestore import AsyncClient

from backend.models.project import Project, ProjectCreate
from backend.models.job import Job, JobCreate, JobStatus
from backend.core.dynamic import DynamicSignatureFactory, SchemaValidationError
from backend.core.config import settings

logger = logging.getLogger(__name__)

class InsufficientCreditsError(Exception):
    """Raised when a user has insufficient credits for an operation."""
    pass

class FirestoreService:
    def __init__(self, client: Optional[AsyncClient] = None):
        """
        Initialize Firestore Service.
        
        Args:
            client: Optional AsyncClient instance. If None, creates a default client.
        """
        self.db = client if client else AsyncClient()
        self.users_ref = self.db.collection('users')
        self.projects_ref = self.db.collection('projects')

    async def create_user(self, uid: str, email: str) -> None:
        """Create or initialize a user with default credits."""
        doc_ref = self.users_ref.document(uid)
        await doc_ref.set({
            'uid': uid,
            'email': email,
            'credits_balance': settings.DEFAULT_USER_CREDITS,
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }, merge=True)
        logger.info(f"User {uid} created/updated.")

    async def get_user(self, uid: str) -> Optional[Dict[str, Any]]:
        """Retrieve user profile."""
        doc = await self.users_ref.document(uid).get()
        if doc.exists:
            return doc.to_dict()
        return None

    async def deduct_credits(self, uid: str, amount: int) -> int:
        """
        Deduct credits from user balance atomically.
        
        Raises:
            InsufficientCreditsError: If balance would drop below zero.
            ValueError: If user doesn't exist.
        """
        doc_ref = self.users_ref.document(uid)
        
        # Transactional update usually preferred, but for simple mockable implementation:
        # We will fetch first then update, or use transform if supported.
        # But to support logic check 'insufficient', we need to read.
        
        # NOTE: Using Firestore transaction for atomicity.
        # But we need to ensure non-negative.
        
        @firestore.transactional
        async def update_balance_in_transaction(transaction, doc_ref):
            snapshot = await doc_ref.get(transaction=transaction)
            if not snapshot.exists:
                raise ValueError(f"User {uid} not found")
            
            data = snapshot.to_dict()
            current_balance = data.get('credits_balance', 0)
            
            if current_balance < amount:
                raise InsufficientCreditsError(f"Insufficient credits. Required: {amount}, Available: {current_balance}")
            
            new_balance = current_balance - amount
            transaction.update(doc_ref, {
                'credits_balance': new_balance,
                'updated_at': datetime.utcnow()
            })
            return new_balance

        try:
            transaction = self.db.transaction()
            new_balance = await update_balance_in_transaction(transaction, doc_ref)
            return new_balance
        except Exception as e:
            logger.error(f"Transaction failed for user {uid}: {e}")
            raise e

    async def create_project(self, owner_uid: str, data: ProjectCreate) -> Project:
        """Create a new project with validation."""
        # Validate schema first
        try:
            DynamicSignatureFactory.validate_schema(data.schema_definition)
        except SchemaValidationError as e:
            raise e
        
        # Generate API Key
        # Separating concern: API Key generation logic could be in domain/utils
        api_key_suffix = secrets.token_hex(settings.PROJECT_ID_LENGTH)
        api_key = f"{settings.PROJECT_API_KEY_PREFIX}{api_key_suffix}"
        
        # ID is auto-gen or random
        project_id = self.projects_ref.document().id
        
        now = datetime.utcnow()
        project = Project(
            id=project_id,
            owner_uid=owner_uid,
            name=data.name,
            api_key=api_key,
            schema_definition=data.schema_definition,
            created_at=now,
            updated_at=now
        )
        
        await self.projects_ref.document(project_id).set(project.model_dump())
        return project

    async def get_project_by_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        """Retrieve project by API Key (for middleware methods)."""
        # Query for API key
        query = self.projects_ref.where('api_key', '==', api_key).limit(1)
        docs = await query.get()
        # docs is a list
        if not docs:
            return None
        return docs[0].to_dict()

    async def create_job(self, project_id: str, data: JobCreate) -> Job:
        """Create a background job in subcollection."""
        job_ref = self.projects_ref.document(project_id).collection('jobs').document()
        job_id = job_ref.id
        
        now = datetime.utcnow()
        job = Job(
            id=job_id,
            project_id=project_id,
            type=data.type,
            status=JobStatus.QUEUED,
            config=data.config,
            created_at=now
        )
        
        await job_ref.set(job.model_dump())
        return job

    async def update_job_status(self, project_id: str, job_id: str, status: JobStatus, result: Optional[Dict] = None, error: str = None):
        """Update job status and timestamps."""
        job_ref = self.projects_ref.document(project_id).collection('jobs').document(job_id)
        
        updates = {
            'status': status,
            'updated_at': datetime.utcnow() # If we had this field
        }
        
        if status == JobStatus.RUNNING:
            updates['started_at'] = datetime.utcnow()
        elif status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
            updates['completed_at'] = datetime.utcnow()
        
        if result:
            updates['result'] = result
        if error:
            updates['error'] = error
            
        await job_ref.update(updates)

    async def get_project(self, project_id: str) -> Optional[Project]:
        """Get project by ID."""
        doc = await self.projects_ref.document(project_id).get()
        if doc.exists:
            return Project(**doc.to_dict())
        return None

    async def list_projects(self, owner_uid: str) -> List[Project]:
        """List all projects for a user."""
        query = self.projects_ref.where('owner_uid', '==', owner_uid)
        docs = await query.get()
        return [Project(**doc.to_dict()) for doc in docs]

    async def list_jobs(self, project_id: str) -> List[Job]:
        """List all jobs for a project."""
        query = self.projects_ref.document(project_id).collection('jobs')
        docs = await query.get()
        return [Job(**doc.to_dict()) for doc in docs]

    async def get_job(self, project_id: str, job_id: str) -> Optional[Job]:
        """Get job by ID."""
        doc = await self.projects_ref.document(project_id).collection('jobs').document(job_id).get()
        if doc.exists:
            return Job(**doc.to_dict())
        return None

