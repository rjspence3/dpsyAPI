import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import dspy
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from backend.api import projects, jobs, runtime, internal, optimize
from backend.core.config import settings
from backend.core.logging import configure_logging
from backend.middleware.security_headers import SecurityHeadersMiddleware
from backend.api.dependencies import get_firestore_service, get_gcs_service, reset_services

configure_logging()
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.ANTHROPIC_API_KEY:
        try:
            lm = dspy.LM('anthropic/claude-haiku-3-5', api_key=settings.ANTHROPIC_API_KEY)
            dspy.configure(lm=lm)
            logger.info("DSPy configured with Anthropic (claude-haiku-3-5)")
        except Exception as e:
            logger.error(f"Failed to configure DSPy: {e}")
    else:
        logger.warning("ANTHROPIC_API_KEY not set. DSPy functionality will fail at runtime.")

    try:
        from backend.api.dependencies import get_firestore_service
        fs = get_firestore_service()
        recovered = await fs.recover_stuck_jobs()
        if recovered:
            logger.info(f"Startup: recovered {recovered} stuck jobs")
    except Exception as e:
        logger.warning(f"Startup: stuck job recovery failed: {e}")

    yield

    reset_services()
    logger.info("Application shutdown: services reset.")


app = FastAPI(title="DSPy-SaaS API", version="1.0.0", lifespan=lifespan)

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"error": {"code": "RATE_LIMITED", "message": "Too many requests. Please slow down."}},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}},
    )


app.add_middleware(SecurityHeadersMiddleware)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id", str(uuid.uuid4()))
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


@app.middleware("http")
async def body_size_limit_middleware(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > settings.MAX_REQUEST_BODY_BYTES:
        return JSONResponse(
            status_code=413,
            content={"error": {"code": "PAYLOAD_TOO_LARGE", "message": "Request body too large."}},
        )
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-Id"],
)

app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(jobs.router, prefix="/api/projects", tags=["jobs"])
app.include_router(runtime.router, prefix="/api/runtime", tags=["runtime"])
app.include_router(internal.router, prefix="/internal", tags=["internal"])
app.include_router(optimize.router, prefix="/api/optimize", tags=["optimize"])


@app.get("/health")
async def health_check(
    fs: object = Depends(get_firestore_service),
    gcs: object = Depends(get_gcs_service),
):
    checks = {}
    overall = "ok"

    try:
        await fs.get_user("__health_probe__")
        checks["firestore"] = "ok"
    except Exception:
        checks["firestore"] = "degraded"
        overall = "degraded"

    try:
        bucket_exists = await gcs.check_bucket()
        checks["gcs"] = "ok" if bucket_exists else "degraded"
        if not bucket_exists:
            overall = "degraded"
    except Exception:
        checks["gcs"] = "degraded"
        overall = "degraded"

    status_code = 200 if overall == "ok" else 503

    return JSONResponse(
        status_code=status_code,
        content={
            "status": overall,
            "version": "1.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "checks": checks,
        },
    )
