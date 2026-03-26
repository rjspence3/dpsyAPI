import logging

logger = logging.getLogger(__name__)

DEMO_USER_UID = "demo-user"


async def get_current_user_uid() -> str:
    """Clerk auth removed — returns a fixed demo UID for all requests."""
    return DEMO_USER_UID
