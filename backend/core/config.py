import os

class Settings:
    DEFAULT_USER_CREDITS: int = 500
    PROJECT_API_KEY_PREFIX: str = "sk_proj_"
    PROJECT_ID_LENGTH: int = 16
    
    # Environment Variables
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY")
    GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID")
    GCS_BUCKET_NAME: str = os.getenv("GCS_BUCKET_NAME")
    STRIPE_SECRET_KEY: str = os.getenv("STRIPE_SECRET_KEY")
    
    # CORS
    ALLOWED_ORIGINS: list[str] = os.getenv("ALLOWED_ORIGINS", "*").split(",")

settings = Settings()
