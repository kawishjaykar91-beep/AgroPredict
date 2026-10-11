"""Tests verifying production security hardening, PostgreSQL compatibility, and Render readiness."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine

from greenhouse.config import Settings
from greenhouse.db import create_engine_for, init_db
from greenhouse.main import create_app


def test_production_rejects_default_jwt_secret() -> None:
    """In production mode, the application must refuse the default insecure JWT secret."""
    settings = Settings(
        environment="production",
        jwt_secret_key="insecure-dev-secret-change-me-before-deploying",
        greenhouse_api_key="valid-secure-api-key-12345",
        database_url="sqlite:///:memory:",
    )
    with pytest.raises(ValueError, match="JWT_SECRET_KEY must be set"):
        create_app(settings)


def test_production_rejects_empty_jwt_secret() -> None:
    """In production mode, empty or short JWT secrets must be rejected."""
    settings = Settings(
        environment="production",
        jwt_secret_key="short",
        greenhouse_api_key="valid-secure-api-key-12345",
        database_url="sqlite:///:memory:",
    )
    with pytest.raises(ValueError, match="JWT_SECRET_KEY must be set"):
        create_app(settings)


def test_production_rejects_missing_api_key() -> None:
    """In production mode, device ingestion must require an API key to prevent open writes."""
    settings = Settings(
        environment="production",
        jwt_secret_key="super-secret-production-jwt-key-min-32-chars",
        greenhouse_api_key="",
        database_url="sqlite:///:memory:",
    )
    with pytest.raises(ValueError, match="GREENHOUSE_API_KEY must be set"):
        create_app(settings)


def test_production_accepts_valid_configuration() -> None:
    """In production mode with proper keys configured, application initializes cleanly."""
    settings = Settings(
        environment="production",
        jwt_secret_key="super-secret-production-jwt-key-min-32-chars",
        greenhouse_api_key="hardware-device-secret-key-12345",
        database_url="sqlite:///:memory:",
    )
    app = create_app(settings)
    assert app is not None


def test_postgres_url_normalization() -> None:
    """Ensure Render/Supabase postgres:// URL is rewritten to postgresql:// for SQLAlchemy."""
    from greenhouse.db import normalize_database_url

    url = "postgres://usr:pwd@host.render.com:5432/db"
    normalized = normalize_database_url(url)
    assert normalized == "postgresql://usr:pwd@host.render.com:5432/db"

    # Already valid postgresql URL is preserved
    pg_url = "postgresql://usr:pwd@host.supabase.co:5432/postgres"
    assert normalize_database_url(pg_url) == pg_url



def test_cors_origin_alias_and_normalization() -> None:
    """Ensure CORS origins strip trailing slashes and support both field and alias names."""
    settings = Settings(cors_allowed_origins="https://myfrontend.onrender.com/, https://custom.domain.com")
    assert settings.cors_origins_list == [
        "https://myfrontend.onrender.com",
        "https://custom.domain.com",
    ]


def test_schema_init_and_idempotent_migrations() -> None:
    """Ensure init_db creates all tables and safely checks columns across runs."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    # Second invocation tests idempotency
    init_db(engine)
    engine.dispose()
