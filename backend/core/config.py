from typing import List, Literal
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DEFAULT_USER_CREDITS: int = 500
    PROJECT_API_KEY_PREFIX: str = "sk_proj_"
    PROJECT_ID_LENGTH: int = 16

    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GCP_PROJECT_ID: str = ""
    GCS_BUCKET_NAME: str = ""
    STRIPE_SECRET_KEY: str = ""

    CLOUD_TASKS_QUEUE: str = ""
    CLOUD_TASKS_LOCATION: str = ""
    CLOUD_TASKS_SERVICE_URL: str = ""
    CLOUD_TASKS_SERVICE_ACCOUNT: str = ""
    CLOUD_TASKS_DISPATCH_DEADLINE: int = 1800

    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000"]
    ENVIRONMENT: Literal["production", "staging", "development"] = "production"
    MOCK_AUTH_MODE: bool = False

    MAX_REQUEST_BODY_BYTES: int = 1_048_576
    MAX_PAGINATION_LIMIT: int = 100
    DEFAULT_PAGINATION_LIMIT: int = 50
    MAX_NUM_EXAMPLES: int = 500

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("ALLOWED_ORIGINS")
    @classmethod
    def reject_wildcard_origins(cls, v):
        if "*" in v:
            raise ValueError("ALLOWED_ORIGINS must not contain wildcard '*'. Specify explicit origins.")
        return v

    @field_validator("MOCK_AUTH_MODE")
    @classmethod
    def mock_auth_requires_development(cls, v, info):
        if v and info.data.get("ENVIRONMENT") != "development":
            raise ValueError("MOCK_AUTH_MODE can only be enabled when ENVIRONMENT=development")
        return v

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
