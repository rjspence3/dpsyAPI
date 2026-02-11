import os
import httpx
import logging
import jwt
from fastapi import Request, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional

logger = logging.getLogger(__name__)

security = HTTPBearer()

# Auth Configuration
CLERK_SECRET_KEY = os.getenv("CLERK_SECRET_KEY")
CLERK_PEM_PUBLIC_KEY = os.getenv("CLERK_PEM_PUBLIC_KEY")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
MOCK_AUTH_MODE = (
    os.getenv("MOCK_AUTH_MODE", "false").lower() == "true"
    and ENVIRONMENT != "production"
)

def verify_token(token: str) -> dict:
    """
    Verifies the JWT token signature and returns the decoded payload.
    """
    try:
        if CLERK_PEM_PUBLIC_KEY:
            # Use Public Key verification (RSA) - Recommended for Clerk
            key = CLERK_PEM_PUBLIC_KEY.replace("\\n", "\n")
            return jwt.decode(token, key=key, algorithms=["RS256"])
        elif CLERK_SECRET_KEY:
            # Use Secret Key verification (HS256) - Less common for Clerk frontend tokens but supported
            return jwt.decode(token, key=CLERK_SECRET_KEY, algorithms=["HS256"])
        elif MOCK_AUTH_MODE:
            logger.warning("SECURITY WARNING: MOCK_AUTH_MODE is enabled. Skipping signature verification.")
            return jwt.decode(token, options={"verify_signature": False})
        else:
            # No keys configured and not in mock mode
            error_msg = "Server misconfiguration: Missing CLERK_PEM_PUBLIC_KEY or CLERK_SECRET_KEY."
            logger.critical(error_msg)
            raise Exception(error_msg)

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token attempt: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(status_code=500, detail="Authentication service error")

async def get_current_user_uid(credentials: HTTPAuthorizationCredentials = Security(security)) -> str:
    """
    Verify the Bearer token against Clerk.
    Returns the user ID (sub) if valid.
    """
    token = credentials.credentials
    payload = verify_token(token)
    return payload["sub"]
