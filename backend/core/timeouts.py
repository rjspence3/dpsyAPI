import asyncio

FIRESTORE_TIMEOUT = 10
GCS_UPLOAD_TIMEOUT = 30
GCS_DOWNLOAD_TIMEOUT = 30
DSPY_PREDICT_TIMEOUT = 60
DSPY_COMPILE_TIMEOUT = 300
DSPY_GENERATE_TIMEOUT = 120


class CloudTimeoutError(Exception):
    def __init__(self, operation: str, timeout: float):
        self.operation = operation
        self.timeout = timeout
        super().__init__(f"{operation} timed out after {timeout}s")


async def with_timeout(coro, timeout: float, operation_name: str):
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        raise CloudTimeoutError(operation_name, timeout)
