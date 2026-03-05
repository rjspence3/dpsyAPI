import pytest
from pydantic import ValidationError


class TestSettings:
    def test_required_fields_reject_missing(self, monkeypatch):
        from backend.core.config import Settings
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
        monkeypatch.delenv("GCS_BUCKET_NAME", raising=False)
        with pytest.raises(ValidationError) as exc_info:
            Settings(_env_file=None)
        errors = exc_info.value.errors()
        field_names = {e["loc"][0] for e in errors}
        assert "OPENAI_API_KEY" in field_names
        assert "GCP_PROJECT_ID" in field_names
        assert "GCS_BUCKET_NAME" in field_names

    def test_valid_settings_construct(self):
        from backend.core.config import Settings
        s = Settings(
            OPENAI_API_KEY="sk-test",
            GCP_PROJECT_ID="proj",
            GCS_BUCKET_NAME="bucket",
            ENVIRONMENT="development",
        )
        assert s.OPENAI_API_KEY == "sk-test"
        assert s.ENVIRONMENT == "development"

    def test_wildcard_origins_rejected(self):
        from backend.core.config import Settings
        with pytest.raises(ValidationError, match="wildcard"):
            Settings(
                OPENAI_API_KEY="sk-test",
                GCP_PROJECT_ID="proj",
                GCS_BUCKET_NAME="bucket",
                ALLOWED_ORIGINS=["*"],
            )

    def test_wildcard_string_origins_rejected(self):
        from backend.core.config import Settings
        with pytest.raises(ValidationError, match="wildcard"):
            Settings(
                OPENAI_API_KEY="sk-test",
                GCP_PROJECT_ID="proj",
                GCS_BUCKET_NAME="bucket",
                ALLOWED_ORIGINS="*",
            )

    def test_comma_separated_origins_parsed(self):
        from backend.core.config import Settings
        s = Settings(
            OPENAI_API_KEY="sk-test",
            GCP_PROJECT_ID="proj",
            GCS_BUCKET_NAME="bucket",
            ALLOWED_ORIGINS="http://a.com, http://b.com",
        )
        assert s.ALLOWED_ORIGINS == ["http://a.com", "http://b.com"]

    def test_mock_auth_rejected_in_production(self):
        from backend.core.config import Settings
        with pytest.raises(ValidationError, match="MOCK_AUTH_MODE"):
            Settings(
                OPENAI_API_KEY="sk-test",
                GCP_PROJECT_ID="proj",
                GCS_BUCKET_NAME="bucket",
                ENVIRONMENT="production",
                MOCK_AUTH_MODE=True,
            )

    def test_mock_auth_allowed_in_development(self):
        from backend.core.config import Settings
        s = Settings(
            OPENAI_API_KEY="sk-test",
            GCP_PROJECT_ID="proj",
            GCS_BUCKET_NAME="bucket",
            ENVIRONMENT="development",
            MOCK_AUTH_MODE=True,
        )
        assert s.MOCK_AUTH_MODE is True

    def test_invalid_environment_rejected(self):
        from backend.core.config import Settings
        with pytest.raises(ValidationError):
            Settings(
                OPENAI_API_KEY="sk-test",
                GCP_PROJECT_ID="proj",
                GCS_BUCKET_NAME="bucket",
                ENVIRONMENT="testing",
            )

    def test_default_pagination_values(self):
        from backend.core.config import Settings
        s = Settings(
            OPENAI_API_KEY="sk-test",
            GCP_PROJECT_ID="proj",
            GCS_BUCKET_NAME="bucket",
        )
        assert s.MAX_PAGINATION_LIMIT == 100
        assert s.DEFAULT_PAGINATION_LIMIT == 50
        assert s.MAX_NUM_EXAMPLES == 500
        assert s.MAX_REQUEST_BODY_BYTES == 1_048_576
