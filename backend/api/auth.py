import logging
import jwt
from fastapi import HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.core.config import settings

logger = logging.getLogger(__name__)

security = HTTPBearer()

CLERK_PEM_PUBLIC_KEY = None
CLERK_SECRET_KEY = None

try:
    from backend.core.config import settings as _s
    import os
    CLERK_SECRET_KEY = os.getenv("CLERK_SECRET_KEY")
    CLERK_PEM_PUBLIC_KEY = os.getenv("CLERK_PEM_PUBLIC_KEY")
except Exception:
    pass

JWT_REQUIRED_CLAIMS = {"require": ["exp", "sub", "iat"]}


def verify_token(token: str) -> dict:
    try:
        if CLERK_PEM_PUBLIC_KEY:
            key = CLERK_PEM_PUBLIC_KEY.replace("\\n", "\n")
            return jwt.decode(token, key=key, algorithms=["RS256"], options=JWT_REQUIRED_CLAIMS)
        elif CLERK_SECRET_KEY:
            return jwt.decode(token, key=CLERK_SECRET_KEY, algorithms=["HS256"], options=JWT_REQUIRED_CLAIMS)
        elif settings.MOCK_AUTH_MODE and settings.ENVIRONMENT == "development":
            logger.warning("SECURITY WARNING: MOCK_AUTH_MODE is enabled. Skipping signature verification.")
            return jwt.decode(token, options={"verify_signature": False, **JWT_REQUIRED_CLAIMS})
        else:
            error_msg = "Server misconfiguration: Missing CLERK_PEM_PUBLIC_KEY or CLERK_SECRET_KEY."
            logger.critical(error_msg)
            raise HTTPException(status_code=500, detail="Authentication service error")

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.MissingRequiredClaimError as e:
        logger.warning(f"Token missing required claim: {e}")
        raise HTTPException(status_code=401, detail="Invalid token: missing required claims")
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token attempt: {e}")
        raise HTTPException(status_code=401, detail="Invalid token")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(status_code=500, detail="Authentication service error")


async def get_current_user_uid(credentials: HTTPAuthorizationCredentials = Security(security)) -> str:
    token = credentials.credentials
    payload = verify_token(token)
    sub = payload.get("sub")
    if sub is None:
        raise HTTPException(status_code=401, detail="Invalid token: missing subject")
    return sub
