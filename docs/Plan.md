# DSPy-SaaS ("The Arbitrage Factory") - Implementation Specification

**Version:** 2.0 (Implementation-Ready)
**Status:** Ready for Development
**Original PRD Version:** 1.0 (Reviewed and Enhanced)

---

## Executive Summary

A serverless platform enabling non-technical users to define AI logic via a schema builder, auto-generate training data using a "Teacher" model, and compile optimized DSPy agents that run on a cheaper "Student" model—achieving 10-20x cost reduction compared to raw prompts.

**Key Decisions Made:**
- Auth Provider: Clerk (simpler than Firebase Auth)
- Database: Firestore + GCS
- Deployment: Google Cloud Run (serverless)
- Payment: Stripe with credit-based billing
- DSPy Optimizer: BootstrapFewShot for MVP (MIPROv2 deferred to v1.1)

---

## Decision Log

| ID | Decision | Options Considered | Rationale |
|----|----------|-------------------|-----------|
| D-001 | Clerk for Auth | Clerk, Firebase Auth, Auth0 | Fastest implementation, good Next.js integration |
| D-002 | Firestore for DB | Firestore, PostgreSQL, MongoDB | Native GCP integration, serverless scaling |
| D-003 | BootstrapFewShot for MVP | MIPROv2, BootstrapFewShot | MIPROv2 requires longer runs; BootstrapFewShot faster for MVP |
| D-004 | Credit system (100 credits = $1) | Per-call billing, subscription | Simpler accounting, familiar to users |
| D-005 | Static API keys per project | JWT per-call, OAuth | Simpler for webhooks/integrations |
| D-006 | GCS for artifacts | GCS, Firestore blobs | Cost-effective for large JSON files |

---

## Requirements

### Functional Requirements

| ID | Requirement | Acceptance Criteria | Priority |
|----|-------------|---------------------|----------|
| FR-001 | User can create account via Clerk | User signs up, email verified, redirected to dashboard | P0 |
| FR-002 | User can create a new project with schema definition | Schema saved to Firestore, project appears in list | P0 |
| FR-003 | Schema builder supports input/output field definition | Fields have name (1-50 chars, alphanumeric_), type (str/int/float/bool), description (1-200 chars) | P0 |
| FR-004 | User can trigger synthetic data generation | Job created, 50 examples generated, stored in GCS, credits deducted | P0 |
| FR-005 | User can trigger optimization job | Job created, compiled program saved to GCS, metrics calculated, credits deducted | P0 |
| FR-006 | User can view job status and progress | Status updates within 5s of change, shows queued/running/completed/failed | P0 |
| FR-007 | User can invoke compiled agent via REST API | API returns inference result within 5s, proper error handling | P0 |
| FR-008 | User can view cost comparison (baseline vs optimized) | Shows estimated costs per 1000 calls for both tiers | P1 |
| FR-009 | User can regenerate API key | Old key invalidated, new key generated, shown once | P1 |
| FR-010 | User can delete project | Project and all artifacts deleted, credits not refunded | P2 |

### Non-Functional Requirements

| ID | Requirement | Metric | Target |
|----|-------------|--------|--------|
| NFR-001 | API response time (inference) | P95 latency | < 3000ms |
| NFR-002 | API response time (non-inference) | P95 latency | < 500ms |
| NFR-003 | System availability | Uptime | 99.5% |
| NFR-004 | Concurrent users | Active sessions | 100 |
| NFR-005 | Data generation job duration | Wall clock | < 5 minutes for 50 examples |
| NFR-006 | Optimization job duration | Wall clock | < 10 minutes |
| NFR-007 | Artifact storage | Retention | 90 days after last access |

### Constraints

| ID | Constraint | Reason |
|----|------------|--------|
| C-001 | Must use GCP services only | Existing infrastructure |
| C-002 | No persistent servers | Cost control, serverless architecture |
| C-003 | Python 3.11+ for backend | DSPy compatibility |
| C-004 | Node 20+ for frontend | Next.js 14 requirement |

### Out of Scope (v1.0)

- Custom model fine-tuning (not DSPy compilation)
- Team collaboration / multi-user projects
- Scheduled/recurring jobs
- Custom evaluation metrics
- Self-hosted model support (Ollama, vLLM)
- MIPROv2 optimizer (deferred to v1.1)
- Webhook notifications for job completion

---

## Architecture

### System Context

```
┌─────────────┐     ┌─────────────────────────────────────────────────┐
│   User      │────▶│              DSPy-SaaS Platform                 │
│  (Browser)  │◀────│                                                 │
└─────────────┘     │  ┌─────────┐  ┌─────────┐  ┌─────────────────┐  │
                    │  │ Next.js │──│ FastAPI │──│ Firestore + GCS │  │
                    │  │(Vercel) │  │(CloudRun)│  │                 │  │
                    │  └─────────┘  └─────────┘  └─────────────────┘  │
                    └─────────────────────────────────────────────────┘
                                        │
                    ┌───────────────────┼───────────────────┐
                    ▼                   ▼                   ▼
              ┌──────────┐       ┌──────────┐       ┌──────────┐
              │  Clerk   │       │  Stripe  │       │  OpenAI  │
              │  (Auth)  │       │(Payments)│       │  (LLMs)  │
              └──────────┘       └──────────┘       └──────────┘
```

### Component Architecture

| Component | Responsibility | Technology | Deployment |
|-----------|---------------|------------|------------|
| Web Frontend | UI, user interactions | Next.js 14, Shadcn, Tailwind | Vercel |
| API Backend | Business logic, DSPy execution | FastAPI, Python 3.11 | Cloud Run |
| Auth Service | User authentication | Clerk | Managed |
| Database | User/Project state | Firestore | Managed |
| Object Storage | Large artifacts (datasets, compiled programs) | GCS | Managed |
| Payment Service | Credit purchases, billing | Stripe | Managed |

### Data Flow: Optimization Job

```
1. User clicks "Start Optimization"
2. Frontend → POST /api/jobs/optimize { project_id, student_model }
3. Backend validates credits (>= 10)
4. Backend creates job record (status: "queued")
5. Backend starts async optimization:
   a. Load schema_definition from Firestore
   b. Load dataset.json from GCS
   c. Construct DynamicSignature
   d. Initialize Teacher LM (gpt-4o) and Student LM (gpt-4o-mini)
   e. Run BootstrapFewShot optimizer
   f. Save compiled_program.json to GCS
   g. Calculate metrics (accuracy, cost_savings)
   h. Update job record (status: "completed", metrics, artifact_url)
   i. Deduct 10 credits
6. Frontend polls job status every 3 seconds
7. Frontend displays completion with metrics
```

---

## Data Models

### Firestore: `users` Collection

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| `uid` | string | Yes | - | Primary key, from Clerk | User identifier |
| `email` | string | Yes | - | Valid email format | User email |
| `credits_balance` | integer | Yes | 500 | >= 0 | Credits (100 = $1.00) |
| `created_at` | timestamp | Yes | now() | Immutable | Account creation time |
| `updated_at` | timestamp | Yes | now() | Auto-updated | Last modification |

### Firestore: `projects` Collection

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| `id` | string | Yes | UUID v4 | Primary key | Project identifier |
| `owner_uid` | string | Yes | - | FK to users.uid | Project owner |
| `name` | string | Yes | - | 1-100 chars, non-empty | Display name |
| `api_key` | string | Yes | Generated | `sk_proj_[32 hex chars]` | Static API key |
| `schema_definition` | map | Yes | - | See Schema Definition below | Logic definition |
| `status` | string | Yes | "draft" | draft\|ready\|optimized | Project state |
| `created_at` | timestamp | Yes | now() | Immutable | Creation time |
| `updated_at` | timestamp | Yes | now() | Auto-updated | Last modification |

#### Schema Definition Structure

```typescript
interface SchemaDefinition {
  inputs: SchemaField[];   // 1-10 fields
  outputs: SchemaField[];  // 1-10 fields
}

interface SchemaField {
  name: string;        // 1-50 chars, pattern: ^[a-zA-Z][a-zA-Z0-9_]*$
  type: "str" | "int" | "float" | "bool";
  desc: string;        // 1-200 chars, non-empty
}
```

**Validation Rules:**
- `inputs` array: minimum 1, maximum 10 fields
- `outputs` array: minimum 1, maximum 10 fields
- Field `name` must be unique within inputs and within outputs
- Field `name` pattern: starts with letter, alphanumeric + underscore only

### Firestore: `projects/{id}/jobs` Sub-Collection

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| `id` | string | Yes | UUID v4 | Primary key | Job identifier |
| `type` | string | Yes | - | "data_gen" \| "optimization" | Job type |
| `status` | string | Yes | "queued" | queued\|running\|completed\|failed | Current state |
| `config` | map | Yes | - | See Job Config below | Job parameters |
| `artifact_url` | string | No | null | Valid GCS URI | Output location |
| `metrics` | map | No | null | See Metrics below | Results |
| `error` | map | No | null | See Error below | Failure details |
| `credits_cost` | integer | Yes | - | > 0 | Credits charged |
| `created_at` | timestamp | Yes | now() | Immutable | Job creation |
| `started_at` | timestamp | No | null | - | Execution start |
| `completed_at` | timestamp | No | null | - | Execution end |

#### Job Config Structure

```typescript
// For data_gen jobs
interface DataGenConfig {
  teacher_model: string;      // e.g., "gpt-4o"
  num_examples: number;       // Default: 50, range: 10-200
}

// For optimization jobs
interface OptimizationConfig {
  teacher_model: string;      // e.g., "gpt-4o"
  student_model: string;      // e.g., "gpt-4o-mini"
  optimizer: "bootstrap";     // MVP: only bootstrap
}
```

#### Metrics Structure

```typescript
interface DataGenMetrics {
  examples_generated: number;
  generation_time_seconds: number;
}

interface OptimizationMetrics {
  accuracy: number;              // 0-100 percentage
  baseline_cost_per_1k: number;  // USD
  optimized_cost_per_1k: number; // USD
  cost_savings_ratio: number;    // e.g., 20 means 20x cheaper
  optimization_time_seconds: number;
}
```

#### Error Structure

```typescript
interface JobError {
  code: string;       // e.g., "OPENAI_RATE_LIMIT"
  message: string;    // User-friendly message
  details?: string;   // Technical details for debugging
}
```

### GCS Artifact Schemas

#### Dataset Artifact (`gs://bucket/datasets/{job_id}.json`)

```typescript
interface DatasetArtifact {
  version: "1.0";
  project_id: string;
  job_id: string;
  created_at: string;  // ISO 8601
  schema: SchemaDefinition;
  examples: Example[];
}

interface Example {
  id: string;          // UUID
  inputs: Record<string, any>;   // Matches schema inputs
  outputs: Record<string, any>;  // Matches schema outputs
}
```

#### Compiled Program Artifact (`gs://bucket/compiled/{job_id}.json`)

```typescript
interface CompiledProgramArtifact {
  version: "1.0";
  project_id: string;
  job_id: string;
  created_at: string;           // ISO 8601
  schema: SchemaDefinition;
  optimizer: "bootstrap";
  student_model: string;
  demos: Example[];             // Few-shot examples selected by optimizer
  metrics: OptimizationMetrics;
}
```

---

## API Specifications

### Authentication

All API endpoints (except `/health`) require authentication:

**Frontend API calls:** Clerk JWT in `Authorization: Bearer <token>` header
**Runtime API calls:** Project API key in `X-API-Key: sk_proj_...` header

### Error Response Format

All errors return this structure:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": {}
  }
}
```

### Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `UNAUTHORIZED` | 401 | Missing or invalid authentication |
| `FORBIDDEN` | 403 | Valid auth but insufficient permissions |
| `NOT_FOUND` | 404 | Resource does not exist |
| `VALIDATION_ERROR` | 422 | Request body validation failed |
| `INSUFFICIENT_CREDITS` | 402 | User lacks credits for operation |
| `JOB_IN_PROGRESS` | 409 | Cannot start new job while one is running |
| `OPENAI_ERROR` | 502 | OpenAI API error |
| `INTERNAL_ERROR` | 500 | Unexpected server error |

---

### Endpoint: `POST /api/projects`

**Purpose:** Create a new project with schema definition

**Authentication:** Clerk JWT

**Request:**
```json
{
  "name": "Invoice Extractor",
  "schema_definition": {
    "inputs": [
      {"name": "email_body", "type": "str", "desc": "Raw email text containing invoice"}
    ],
    "outputs": [
      {"name": "total", "type": "float", "desc": "Invoice total amount"},
      {"name": "vendor", "type": "str", "desc": "Vendor/company name"}
    ]
  }
}
```

**Validation:**
- `name`: required, string, 1-100 characters
- `schema_definition.inputs`: required, array, 1-10 items
- `schema_definition.outputs`: required, array, 1-10 items
- Each field `name`: required, 1-50 chars, pattern `^[a-zA-Z][a-zA-Z0-9_]*$`
- Each field `type`: required, enum `str|int|float|bool`
- Each field `desc`: required, 1-200 chars

**Success Response (201 Created):**
```json
{
  "data": {
    "id": "proj_abc123",
    "name": "Invoice Extractor",
    "api_key": "sk_proj_a1b2c3d4e5f6...",
    "status": "draft",
    "schema_definition": { ... },
    "created_at": "2025-01-23T12:00:00Z"
  }
}
```

**Error Responses:**
- 401: `UNAUTHORIZED` - Invalid or missing JWT
- 422: `VALIDATION_ERROR` - Schema validation failed

---

### Endpoint: `GET /api/projects/{project_id}`

**Purpose:** Retrieve project details including latest job status

**Authentication:** Clerk JWT

**Path Parameters:**
- `project_id`: string, required

**Success Response (200 OK):**
```json
{
  "data": {
    "id": "proj_abc123",
    "name": "Invoice Extractor",
    "api_key": "sk_proj_••••••••",
    "status": "optimized",
    "schema_definition": { ... },
    "latest_data_gen_job": {
      "id": "job_xyz789",
      "status": "completed",
      "metrics": { "examples_generated": 50 }
    },
    "latest_optimization_job": {
      "id": "job_xyz790",
      "status": "completed",
      "metrics": { "accuracy": 98.5, "cost_savings_ratio": 20 }
    },
    "created_at": "2025-01-23T12:00:00Z"
  }
}
```

**Note:** `api_key` is masked except first 8 and last 4 characters.

---

### Endpoint: `POST /api/projects/{project_id}/api-key/regenerate`

**Purpose:** Generate new API key, invalidating the old one

**Authentication:** Clerk JWT

**Success Response (200 OK):**
```json
{
  "data": {
    "api_key": "sk_proj_new_key_here..."
  },
  "warning": "This key is shown only once. Store it securely."
}
```

---

### Endpoint: `POST /api/jobs/data_gen`

**Purpose:** Start synthetic data generation job

**Authentication:** Clerk JWT

**Request:**
```json
{
  "project_id": "proj_abc123",
  "num_examples": 50
}
```

**Validation:**
- `project_id`: required, must exist, must be owned by user
- `num_examples`: optional, integer, default 50, range 10-200
- User must have >= 5 credits
- No running job for this project

**Success Response (202 Accepted):**
```json
{
  "data": {
    "job_id": "job_xyz789",
    "status": "queued",
    "credits_cost": 5,
    "estimated_duration_seconds": 180
  }
}
```

**Error Responses:**
- 402: `INSUFFICIENT_CREDITS` - Need 5 credits, have X
- 409: `JOB_IN_PROGRESS` - Wait for current job to complete

---

### Endpoint: `POST /api/jobs/optimize`

**Purpose:** Start optimization job to compile agent

**Authentication:** Clerk JWT

**Request:**
```json
{
  "project_id": "proj_abc123",
  "student_model": "gpt-4o-mini"
}
```

**Validation:**
- `project_id`: required, must exist, must have completed data_gen job
- `student_model`: optional, default "gpt-4o-mini", enum `gpt-4o-mini|gpt-3.5-turbo`
- User must have >= 10 credits
- No running job for this project

**Success Response (202 Accepted):**
```json
{
  "data": {
    "job_id": "job_xyz790",
    "status": "queued",
    "credits_cost": 10,
    "estimated_duration_seconds": 300
  }
}
```

---

### Endpoint: `GET /api/jobs/{job_id}`

**Purpose:** Get job status and results

**Authentication:** Clerk JWT

**Success Response (200 OK) - Running:**
```json
{
  "data": {
    "id": "job_xyz789",
    "type": "data_gen",
    "status": "running",
    "progress": 60,
    "started_at": "2025-01-23T12:01:00Z"
  }
}
```

**Success Response (200 OK) - Completed:**
```json
{
  "data": {
    "id": "job_xyz789",
    "type": "optimization",
    "status": "completed",
    "metrics": {
      "accuracy": 98.5,
      "baseline_cost_per_1k": 15.00,
      "optimized_cost_per_1k": 0.75,
      "cost_savings_ratio": 20
    },
    "completed_at": "2025-01-23T12:05:00Z"
  }
}
```

**Success Response (200 OK) - Failed:**
```json
{
  "data": {
    "id": "job_xyz789",
    "type": "data_gen",
    "status": "failed",
    "error": {
      "code": "OPENAI_RATE_LIMIT",
      "message": "OpenAI rate limit exceeded. Please try again in a few minutes."
    }
  }
}
```

---

### Endpoint: `POST /v1/invoke/{project_id}` (Runtime API)

**Purpose:** Execute inference using compiled agent

**Authentication:** `X-API-Key` header with project API key

**Request:**
```json
{
  "email_body": "Dear Customer, Your invoice #1234 for $150.00 from Acme Corp is attached..."
}
```

**Validation:**
- API key must match project
- Project must have status "optimized"
- Request body must match schema inputs (field names and types)

**Success Response (200 OK):**
```json
{
  "data": {
    "total": 150.00,
    "vendor": "Acme Corp"
  },
  "meta": {
    "model": "gpt-4o-mini",
    "latency_ms": 1250,
    "project_id": "proj_abc123"
  }
}
```

**Error Responses:**
- 401: `UNAUTHORIZED` - Invalid API key
- 422: `VALIDATION_ERROR` - Input doesn't match schema
- 503: `PROJECT_NOT_READY` - Optimization not completed

---

## Component Specifications

### Component: DynamicSignatureFactory

**Purpose:** Convert JSON schema definition to DSPy Signature class at runtime

**File Location:** `backend/core/dynamic.py`

**Dependencies:**
- dspy-ai >= 2.4.0

**Interface:**
```python
from typing import Type
import dspy

class DynamicSignatureFactory:
    @staticmethod
    def create_signature(name: str, schema: dict) -> Type[dspy.Signature]:
        """
        Dynamically creates a DSPy Signature class from JSON definition.
        
        Args:
            name: Class name for the signature (e.g., "InvoiceExtractor")
            schema: Schema definition dict with 'inputs' and 'outputs' lists
            
        Returns:
            A dspy.Signature subclass with InputField and OutputField attributes
            
        Raises:
            SchemaValidationError: If schema is malformed
            
        Example:
            schema = {
                "inputs": [{"name": "text", "desc": "Email body", "type": "str"}],
                "outputs": [{"name": "total", "desc": "Sum total", "type": "float"}]
            }
            Sig = DynamicSignatureFactory.create_signature("InvoiceExtractor", schema)
            # Sig is now equivalent to:
            # class InvoiceExtractor(dspy.Signature):
            #     text = dspy.InputField(desc="Email body")
            #     total = dspy.OutputField(desc="Sum total")
        """
        pass
    
    @staticmethod
    def validate_schema(schema: dict) -> None:
        """
        Validates schema structure before signature creation.
        
        Raises:
            SchemaValidationError: With specific field-level errors
        """
        pass
```

**Implementation Requirements:**
1. Use Python's `type()` to dynamically create class
2. Map `type` field to Python types for documentation (not runtime enforcement)
3. Validate field names are valid Python identifiers
4. Validate no duplicate field names within inputs or outputs
5. Add docstring to generated class combining all field descriptions

**Error Handling:**
- `SchemaValidationError("Missing required field: inputs")` - Schema lacks inputs
- `SchemaValidationError("Field name 'class' is a Python reserved word")` - Invalid name
- `SchemaValidationError("Duplicate field name: 'total'")` - Name collision

---

### Component: DataGenerator

**Purpose:** Generate synthetic training examples using Teacher model

**File Location:** `backend/core/generator.py`

**Dependencies:**
- dspy-ai >= 2.4.0
- openai >= 1.0.0

**Interface:**
```python
from dataclasses import dataclass
from typing import List

@dataclass
class GeneratedExample:
    id: str
    inputs: dict
    outputs: dict

class DataGenerator:
    def __init__(self, teacher_model: str = "gpt-4o"):
        """
        Initialize with teacher model.
        
        Args:
            teacher_model: OpenAI model identifier
        """
        pass
    
    async def generate(
        self, 
        signature: type, 
        num_examples: int = 50,
        progress_callback: callable = None
    ) -> List[GeneratedExample]:
        """
        Generate synthetic input/output pairs.
        
        Args:
            signature: DSPy Signature class
            num_examples: Number of examples to generate
            progress_callback: Optional callback(current, total) for progress updates
            
        Returns:
            List of generated examples
            
        Raises:
            OpenAIError: If API call fails after retries
            GenerationError: If examples fail quality validation
        """
        pass
```

**Implementation Requirements:**
1. Use DSPy's `dspy.Predict` with teacher model to generate examples
2. Generate diverse examples (not repetitive)
3. Validate each generated example matches schema types
4. Implement retry logic: 3 attempts with exponential backoff (1s, 2s, 4s)
5. Call `progress_callback(i, num_examples)` after each example

**Error Handling:**
- `OpenAIError("Rate limit exceeded", retry_after=60)` - Rate limited
- `OpenAIError("API key invalid")` - Auth failure
- `GenerationError("Generated output 'total' is not a valid float")` - Type mismatch

---

### Component: AgentOptimizer

**Purpose:** Compile optimized agent using BootstrapFewShot

**File Location:** `backend/core/compiler.py`

**Dependencies:**
- dspy-ai >= 2.4.0

**Interface:**
```python
from dataclasses import dataclass
from typing import List

@dataclass
class OptimizationResult:
    compiled_program: dict  # Serializable program state
    demos: List[dict]       # Selected few-shot examples
    metrics: dict           # accuracy, cost_savings, etc.

class AgentOptimizer:
    def __init__(
        self, 
        teacher_model: str = "gpt-4o",
        student_model: str = "gpt-4o-mini"
    ):
        pass
    
    async def optimize(
        self,
        signature: type,
        training_data: List[dict],
        progress_callback: callable = None
    ) -> OptimizationResult:
        """
        Run BootstrapFewShot optimization.
        
        Args:
            signature: DSPy Signature class
            training_data: List of example dicts with 'inputs' and 'outputs'
            progress_callback: Optional callback(stage, progress)
            
        Returns:
            OptimizationResult with compiled program and metrics
            
        Raises:
            OptimizationError: If optimization fails
        """
        pass
    
    def calculate_metrics(
        self,
        baseline_results: List[dict],
        optimized_results: List[dict]
    ) -> dict:
        """
        Calculate accuracy and cost savings.
        
        Returns:
            {
                "accuracy": 98.5,
                "baseline_cost_per_1k": 15.00,
                "optimized_cost_per_1k": 0.75,
                "cost_savings_ratio": 20
            }
        """
        pass
```

**Implementation Requirements:**
1. Use `dspy.BootstrapFewShot` optimizer
2. Split training data: 80% train, 20% validation
3. Select 3-5 few-shot examples for compiled program
4. Calculate accuracy as % of validation examples with correct outputs
5. Cost calculation based on OpenAI pricing:
   - gpt-4o: $5.00 / 1M input tokens, $15.00 / 1M output tokens
   - gpt-4o-mini: $0.15 / 1M input tokens, $0.60 / 1M output tokens

---

### Component: RuntimeInvoker

**Purpose:** Execute inference using compiled agent with caching

**File Location:** `backend/core/runtime.py`

**Interface:**
```python
from typing import Any, Dict

class RuntimeInvoker:
    def __init__(self, gcs_client, cache_ttl_seconds: int = 300):
        """
        Initialize with GCS client and cache settings.
        
        Args:
            gcs_client: Google Cloud Storage client
            cache_ttl_seconds: How long to cache compiled programs
        """
        pass
    
    async def invoke(
        self,
        project_id: str,
        compiled_artifact_url: str,
        schema: dict,
        inputs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Run inference on compiled agent.
        
        Args:
            project_id: Project identifier
            compiled_artifact_url: GCS URL for compiled program
            schema: Schema definition for validation
            inputs: User-provided inputs matching schema
            
        Returns:
            Dict of outputs matching schema
            
        Raises:
            ValidationError: If inputs don't match schema
            InferenceError: If model call fails
        """
        pass
    
    def _validate_inputs(self, inputs: dict, schema: dict) -> None:
        """Validate inputs match schema definition."""
        pass
    
    def _load_compiled_program(self, artifact_url: str) -> dict:
        """Load from cache or GCS."""
        pass
```

**Implementation Requirements:**
1. Cache compiled programs in memory (LRU cache, max 100 programs)
2. Validate input types match schema:
   - `str`: must be string
   - `int`: must be integer
   - `float`: must be int or float
   - `bool`: must be boolean
3. Load program from GCS if not cached
4. Execute using `dspy.Predict` with student model
5. Timeout: 30 seconds for inference call

**Error Handling:**
- `ValidationError("Missing required input: 'email_body'")` - Missing field
- `ValidationError("Input 'total' must be float, got str")` - Type mismatch
- `InferenceError("Model timeout after 30s")` - Timeout
- `InferenceError("Model returned empty response")` - Invalid response

---

## File Structure

```
/
├── frontend/                       # Next.js 14 App
│   ├── app/
│   │   ├── layout.tsx              # Root layout with Clerk provider
│   │   ├── page.tsx                # Landing/Dashboard
│   │   ├── sign-in/[[...sign-in]]/page.tsx
│   │   ├── sign-up/[[...sign-up]]/page.tsx
│   │   └── projects/
│   │       ├── page.tsx            # Project list
│   │       ├── new/page.tsx        # Schema builder
│   │       └── [id]/
│   │           ├── page.tsx        # Project dashboard
│   │           └── deploy/page.tsx # Deployment/API info
│   ├── components/
│   │   ├── ui/                     # Shadcn components
│   │   ├── schema-editor.tsx       # Input/output field builder
│   │   ├── job-status.tsx          # Job progress display
│   │   ├── regatta-report.tsx      # Cost comparison card
│   │   └── api-key-display.tsx     # Masked key with copy
│   ├── lib/
│   │   ├── api.ts                  # API client functions
│   │   └── utils.ts                # Shared utilities
│   ├── package.json
│   └── tailwind.config.js
│
├── backend/                        # FastAPI App
│   ├── main.py                     # App entrypoint, routes
│   ├── api/
│   │   ├── __init__.py
│   │   ├── projects.py             # Project CRUD endpoints
│   │   ├── jobs.py                 # Job management endpoints
│   │   └── runtime.py              # /v1/invoke endpoint
│   ├── core/
│   │   ├── __init__.py
│   │   ├── dynamic.py              # DynamicSignatureFactory
│   │   ├── generator.py            # DataGenerator
│   │   ├── compiler.py             # AgentOptimizer
│   │   └── runtime.py              # RuntimeInvoker
│   ├── services/
│   │   ├── __init__.py
│   │   ├── firestore.py            # Firestore client wrapper
│   │   ├── gcs.py                  # GCS client wrapper
│   │   └── auth.py                 # Clerk JWT validation
│   ├── models/
│   │   ├── __init__.py
│   │   ├── project.py              # Pydantic models
│   │   ├── job.py
│   │   └── schema.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── tests/
│   ├── backend/
│   │   ├── test_dynamic.py
│   │   ├── test_generator.py
│   │   ├── test_compiler.py
│   │   └── test_api.py
│   └── e2e/
│       └── test_full_flow.py
│
└── README.md
```

---

## Testing Requirements

### Unit Tests

#### DynamicSignatureFactory Tests
| Test ID | Scenario | Input | Expected Output |
|---------|----------|-------|-----------------|
| UT-DYN-001 | Valid schema | Schema with 1 input, 1 output | Valid DSPy Signature class |
| UT-DYN-002 | Multiple fields | Schema with 3 inputs, 2 outputs | Signature with all fields |
| UT-DYN-003 | Empty inputs | Schema with inputs=[] | SchemaValidationError |
| UT-DYN-004 | Invalid field name | Field name "class" | SchemaValidationError |
| UT-DYN-005 | Duplicate names | Two fields named "total" | SchemaValidationError |

#### DataGenerator Tests
| Test ID | Scenario | Input | Expected Output |
|---------|----------|-------|-----------------|
| UT-GEN-001 | Generate 5 examples | Valid signature, num=5 | List of 5 examples |
| UT-GEN-002 | Progress callback | callback function | Called 5 times with (1,5) to (5,5) |
| UT-GEN-003 | Rate limit retry | Mock rate limit, then success | Success after retry |
| UT-GEN-004 | Type validation | Generated float as string | GenerationError |

#### AgentOptimizer Tests
| Test ID | Scenario | Input | Expected Output |
|---------|----------|-------|-----------------|
| UT-OPT-001 | Successful optimization | 50 examples | OptimizationResult with metrics |
| UT-OPT-002 | Few examples | 5 examples | Still works with warning |
| UT-OPT-003 | Metrics calculation | Known inputs/outputs | Correct accuracy and cost |

### Integration Tests

| Test ID | Scenario | Steps | Expected |
|---------|----------|-------|----------|
| IT-001 | Create project flow | Create project → verify in Firestore | Project exists with schema |
| IT-002 | Data gen job flow | Create job → poll status → verify GCS artifact | Dataset in GCS |
| IT-003 | Full optimization flow | Data gen → optimize → invoke | Correct inference result |

### E2E Tests

| Test ID | User Journey | Steps | Assertions |
|---------|--------------|-------|------------|
| E2E-001 | New user complete flow | Sign up → Create project → Generate data → Optimize → Invoke API | All steps succeed, cost comparison shown |
| E2E-002 | Invoice extractor | Create with invoice schema → Train → Test with sample invoice | Extracts total and vendor correctly |

---

## Quality Gates

### Pre-Merge Checklist
- [ ] All unit tests pass
- [ ] Integration tests pass
- [ ] No type errors (mypy for Python, tsc for TypeScript)
- [ ] No lint errors (ruff for Python, eslint for TypeScript)
- [ ] Code coverage >= 80%
- [ ] API contracts match OpenAPI spec
- [ ] No hardcoded credentials or API keys
- [ ] All new endpoints documented

### Pre-Deploy Checklist
- [ ] E2E tests pass against staging
- [ ] Performance benchmarks met (P95 latency)
- [ ] Error monitoring configured (Sentry or similar)
- [ ] Rollback plan documented
- [ ] Environment variables verified in Cloud Run
- [ ] GCS bucket permissions verified
- [ ] Firestore indexes created

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENAI_API_KEY` | Yes | - | OpenAI API key for model access |
| `CLERK_SECRET_KEY` | Yes | - | Clerk backend secret |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Yes | - | Clerk frontend key |
| `GCP_PROJECT_ID` | Yes | - | Google Cloud project |
| `GCS_BUCKET_NAME` | Yes | - | GCS bucket for artifacts |
| `FIRESTORE_DATABASE` | No | "(default)" | Firestore database name |
| `TEACHER_MODEL` | No | "gpt-4o" | Default teacher model |
| `STUDENT_MODEL` | No | "gpt-4o-mini" | Default student model |
| `LOG_LEVEL` | No | "INFO" | Logging verbosity |

---

## Implementation Order

### Phase 1: Foundation (Week 1)
1. Set up Next.js frontend with Clerk auth
2. Set up FastAPI backend with health endpoint
3. Configure Firestore and GCS
4. Deploy "hollow" versions to Vercel + Cloud Run

### Phase 2: Core Data Layer (Week 2)
1. Implement Firestore service (users, projects)
2. Implement GCS service (upload/download)
3. Implement `DynamicSignatureFactory`
4. Create project CRUD endpoints
5. Build Schema Editor UI

### Phase 3: Data Generation (Week 3)
1. Implement `DataGenerator`
2. Implement data_gen job endpoint
3. Add job polling to frontend
4. Test with sample schemas

### Phase 4: Optimization (Week 4)
1. Implement `AgentOptimizer`
2. Implement optimize job endpoint
3. Build Regatta Report UI
4. Test full optimization flow

### Phase 5: Runtime & Polish (Week 5)
1. Implement `RuntimeInvoker` with caching
2. Implement `/v1/invoke` endpoint
3. Build deployment page with API docs
4. E2E testing and bug fixes

---

## Appendix A: Sample Schema - Invoice Extractor

```json
{
  "inputs": [
    {
      "name": "email_body",
      "type": "str",
      "desc": "The full text of an email containing an invoice or receipt"
    }
  ],
  "outputs": [
    {
      "name": "vendor_name",
      "type": "str",
      "desc": "The name of the company or vendor on the invoice"
    },
    {
      "name": "total_amount",
      "type": "float",
      "desc": "The total amount due in USD"
    },
    {
      "name": "invoice_date",
      "type": "str",
      "desc": "The date on the invoice in YYYY-MM-DD format"
    }
  ]
}
```

## Appendix B: Cost Calculation Reference

| Model | Input Cost (per 1M tokens) | Output Cost (per 1M tokens) |
|-------|---------------------------|----------------------------|
| gpt-4o | $5.00 | $15.00 |
| gpt-4o-mini | $0.15 | $0.60 |
| gpt-3.5-turbo | $0.50 | $1.50 |

**Example calculation for 1000 invocations:**
- Average tokens per call: 500 input, 100 output
- gpt-4o: (500 × $5/1M) + (100 × $15/1M) = $0.0025 + $0.0015 = $0.004 per call = $4.00 per 1000
- gpt-4o-mini: (500 × $0.15/1M) + (100 × $0.60/1M) = $0.000075 + $0.00006 = $0.000135 per call = $0.135 per 1000
- Cost savings: $4.00 / $0.135 ≈ 30x