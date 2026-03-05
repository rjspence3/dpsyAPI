import pytest
import jwt
import time
from unittest.mock import patch
from fastapi import HTTPException
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization


def _make_rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return private_pem, public_pem


def _make_token(payload: dict, key: str, algorithm: str = "RS256"):
    return jwt.encode(payload, key, algorithm=algorithm)


class TestVerifyToken:
    def test_rs256_happy_path(self):
        private_pem, public_pem = _make_rsa_keypair()
        now = int(time.time())
        token = _make_token(
            {"sub": "user_123", "exp": now + 3600, "iat": now},
            private_pem,
            "RS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", public_pem), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None):
            from backend.api.auth import verify_token
            payload = verify_token(token)
            assert payload["sub"] == "user_123"

    def test_expired_token_raises_401(self):
        private_pem, public_pem = _make_rsa_keypair()
        now = int(time.time())
        token = _make_token(
            {"sub": "user_123", "exp": now - 10, "iat": now - 100},
            private_pem,
            "RS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", public_pem), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None):
            from backend.api.auth import verify_token
            with pytest.raises(HTTPException) as exc_info:
                verify_token(token)
            assert exc_info.value.status_code == 401
            assert "expired" in exc_info.value.detail.lower()

    def test_missing_sub_claim_raises_401(self):
        private_pem, public_pem = _make_rsa_keypair()
        now = int(time.time())
        token = _make_token(
            {"exp": now + 3600, "iat": now},
            private_pem,
            "RS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", public_pem), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None):
            from backend.api.auth import verify_token
            with pytest.raises(HTTPException) as exc_info:
                verify_token(token)
            assert exc_info.value.status_code == 401

    def test_missing_exp_claim_raises_401(self):
        private_pem, public_pem = _make_rsa_keypair()
        now = int(time.time())
        token = _make_token(
            {"sub": "user_123", "iat": now},
            private_pem,
            "RS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", public_pem), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None):
            from backend.api.auth import verify_token
            with pytest.raises(HTTPException) as exc_info:
                verify_token(token)
            assert exc_info.value.status_code == 401

    def test_mock_auth_only_in_development(self):
        now = int(time.time())
        token = jwt.encode(
            {"sub": "dev_user", "exp": now + 3600, "iat": now},
            "ignored",
            algorithm="HS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", None), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None), \
             patch("backend.api.auth.settings") as mock_settings:
            mock_settings.MOCK_AUTH_MODE = True
            mock_settings.ENVIRONMENT = "development"
            from backend.api.auth import verify_token
            payload = verify_token(token)
            assert payload["sub"] == "dev_user"

    def test_mock_auth_blocked_outside_development(self):
        now = int(time.time())
        token = jwt.encode(
            {"sub": "attacker", "exp": now + 3600, "iat": now},
            "ignored",
            algorithm="HS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", None), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None), \
             patch("backend.api.auth.settings") as mock_settings:
            mock_settings.MOCK_AUTH_MODE = True
            mock_settings.ENVIRONMENT = "production"
            from backend.api.auth import verify_token
            with pytest.raises(HTTPException) as exc_info:
                verify_token(token)
            assert exc_info.value.status_code == 500

    def test_no_keys_no_mock_raises_500(self):
        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", None), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None), \
             patch("backend.api.auth.settings") as mock_settings:
            mock_settings.MOCK_AUTH_MODE = False
            mock_settings.ENVIRONMENT = "production"
            from backend.api.auth import verify_token
            with pytest.raises(HTTPException) as exc_info:
                verify_token("any.token.here")
            assert exc_info.value.status_code == 500


class TestGetCurrentUserUid:
    @pytest.mark.asyncio
    async def test_returns_sub_from_valid_token(self):
        private_pem, public_pem = _make_rsa_keypair()
        now = int(time.time())
        token = _make_token(
            {"sub": "user_abc", "exp": now + 3600, "iat": now},
            private_pem,
            "RS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", public_pem), \
             patch("backend.api.auth.CLERK_SECRET_KEY", None):
            from backend.api.auth import get_current_user_uid
            from unittest.mock import Mock
            creds = Mock()
            creds.credentials = token
            uid = await get_current_user_uid(creds)
            assert uid == "user_abc"

    @pytest.mark.asyncio
    async def test_explicit_none_sub_raises_401(self):
        now = int(time.time())
        token = jwt.encode(
            {"sub": None, "exp": now + 3600, "iat": now},
            "secret",
            algorithm="HS256",
        )

        with patch("backend.api.auth.CLERK_PEM_PUBLIC_KEY", None), \
             patch("backend.api.auth.CLERK_SECRET_KEY", "secret"):
            from backend.api.auth import get_current_user_uid
            from unittest.mock import Mock
            creds = Mock()
            creds.credentials = token
            with pytest.raises(HTTPException) as exc_info:
                await get_current_user_uid(creds)
            assert exc_info.value.status_code == 401
