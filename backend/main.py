import logging
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime

from backend.api import projects, jobs, runtime

from backend.core.config import settings
import dspy

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Configure DSPy
if settings.OPENAI_API_KEY:
    try:
        lm = dspy.LM('openai/gpt-4o-mini', api_key=settings.OPENAI_API_KEY)
        dspy.configure(lm=lm)
        logger.info("DSPy configured with OpenAI (gpt-4o-mini)")
    except Exception as e:
        logger.error(f"Failed to configure DSPy: {e}")
else:
    logger.warning("OPENAI_API_KEY not set. DSPy functionality will fail at runtime.")

app = FastAPI(title="DSPy-SaaS API", version="1.0.0")

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}},
    )

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(jobs.router, prefix="/api/projects", tags=["jobs"])
app.include_router(runtime.router, prefix="/api/runtime", tags=["runtime"])

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok", 
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat()
    }
