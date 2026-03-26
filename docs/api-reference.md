# API Reference

**Base URL:** `https://dpsyapi-backend.up.railway.app`
**Auth:** Clerk JWT via `Authorization: Bearer <token>` (user-facing endpoints)
**Inference auth:** `X-API-Key: <project_api_key>` (inference endpoint only)

---

## Projects

### Create Project

`POST /api/projects/`

Creates a new DSPy optimization project. Returns the plaintext API key — store it securely, it is not retrievable afterwards.

**Auth:** Clerk JWT

**Request body:**
```json
{
  "name": "My Agent",
  "schema_definition": {
    "inputs": [
      {"name": "text", "type": "str", "description": "Input text to classify"}
    ],
    "outputs": [
      {"name": "label", "type": "str", "description": "Predicted category"}
    ]
  }
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `name` | string | Yes | 1–100 characters |
| `schema_definition` | object | Yes | Must include `inputs` and `outputs` arrays |
| `schema_definition.inputs[]` | array | Yes | Each: `{name, type, description?}` |
| `schema_definition.outputs[]` | array | Yes | Each: `{name, type, description?}` |

**Response 201:**
```json
{
  "id": "proj_abc123",
  "name": "My Agent",
  "owner_uid": "user_clerk_id",
  "api_key": "dspy_sk_...",
  "schema_definition": { ... },
  "status": "active",
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z"
}
```

> **Note:** `api_key` is only included in the creation response. Subsequent fetches return a masked hash.

---

### List Projects

`GET /api/projects/`

**Auth:** Clerk JWT

**Query params:**

| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `limit` | integer | none | Max 100 |
| `offset` | integer | 0 | Pagination offset |

**Response 200:** Array of project objects (without plaintext `api_key`)

---

### Get Project

`GET /api/projects/{project_id}`

**Auth:** Clerk JWT

**Response 200:** Project object including `latest_data_gen_job` and `latest_optimization_job` (if any).

**Errors:**
- `404` — Project not found
- `403` — Not your project

---

### Delete Project

`DELETE /api/projects/{project_id}`

**Auth:** Clerk JWT

**Response 204:** No content

---

### Regenerate API Key

`POST /api/projects/{project_id}/api-key`

Invalidates the current API key and issues a new one.

**Auth:** Clerk JWT

**Response 200:**
```json
{
  "api_key": "dspy_sk_..."
}
```

---

## Jobs

Jobs are scoped to a project. Create a `data_gen` job first, then an `optimization` job.

### Create Job

`POST /api/projects/{project_id}/jobs/`

**Auth:** Clerk JWT

**Request body:**
```json
{
  "type": "data_gen",
  "config": {
    "num_examples": 50
  }
}
```

**Job types:**

| Type | Config fields | Credits |
|------|--------------|---------|
| `data_gen` | `num_examples` (1–500, default 50) | 10 |
| `optimization` | `student_model` (default `"gpt-4o-mini"`) | 50 |

**Response 201:** Job object with `status: "queued"`

**Errors:**
- `402` — Insufficient credits
- `400` — Invalid config (e.g. `num_examples > 500`)

---

### Get Job

`GET /api/projects/{project_id}/jobs/{job_id}`

**Auth:** Clerk JWT

**Response 200:**
```json
{
  "id": "job_xyz789",
  "project_id": "proj_abc123",
  "type": "optimization",
  "status": "completed",
  "config": { "student_model": "gpt-4o-mini" },
  "metrics": {
    "accuracy": 87.5,
    "cost_savings_ratio": 12.3,
    "baseline_cost_per_1k": 1.20,
    "optimized_cost_per_1k": 0.098,
    "examples_generated": 50
  },
  "result": { "artifact_path": "gs://bucket/..." },
  "created_at": "2026-01-01T00:00:00Z",
  "started_at": "2026-01-01T00:00:05Z",
  "completed_at": "2026-01-01T00:15:00Z"
}
```

**Job statuses:** `queued` → `running` → `completed` | `failed` | `cancelled`

---

### List Jobs

`GET /api/projects/{project_id}/jobs/`

**Auth:** Clerk JWT

**Query params:** `limit` (max 100), `offset`

**Response 200:** Array of job objects

---

## Inference

Call your optimized agent. Uses `X-API-Key` authentication (not Clerk JWT).

### Invoke

`POST /api/runtime/invoke`

**Auth:** `X-API-Key: <project_api_key>` header

**Request body:**
```json
{
  "inputs": {
    "text": "The product was amazing, I loved it!"
  }
}
```

The `inputs` object must contain all fields defined in your project's `schema_definition.inputs`.

**Response 200:**
```json
{
  "label": "positive"
}
```

The response contains the fields defined in `schema_definition.outputs`.

**Errors:**
- `401` — Missing or invalid API key
- `422` — Missing required input fields, unexpected fields, or type mismatch
- `500` — Inference error

---

## Error Format

All errors follow FastAPI's default format:

```json
{
  "detail": "Human-readable error message"
}
```

Or for structured errors:
```json
{
  "detail": {
    "error": {
      "code": "INTERNAL_ERROR",
      "message": "Detailed description"
    }
  }
}
```

---

## Rate Limits

- **Inference:** 100 requests/minute per API key
- **Jobs:** No hard rate limit, but concurrent jobs per project are queued

## Credits

| Operation | Credit cost |
|-----------|------------|
| Data generation | 10 credits |
| Optimization | 50 credits |

Credits are deducted on successful job completion only. Failed jobs are not charged.
