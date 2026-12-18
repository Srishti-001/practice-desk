from __future__ import annotations

from collections.abc import Iterator
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import sessionmaker

from app.api import create_app
from app.config import Settings
from app.database import create_database_engine
from app.models import Base


@pytest.fixture(autouse=True)
def embedding_model_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    from app import retrieval

    class FixedEmbeddingModel:
        def embed(self, texts: list[str], batch_size: int = 16) -> list[list[float]]:
            return [[1.0] + [0.0] * 383 for _ in texts]

    monkeypatch.setattr(
        retrieval,
        "_create_embedding_model",
        lambda _model_name: FixedEmbeddingModel(),
    )


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    return Settings(
        database_url=os.environ.get("TEST_DATABASE_URL", "sqlite://"),
        secret_key="test-signing-key-not-for-production",
        access_token_ttl_seconds=900,
        storage_dir=str(tmp_path / "storage"),
    )


@pytest.fixture(scope="session")
def postgres_test_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        yield None
        return
    if not os.environ.get("PRACTICE_DESK_DB_SCHEMA", "").startswith("pd_test_"):
        raise RuntimeError("PostgreSQL tests require an isolated test schema")
    engine = create_database_engine(url)
    from alembic.config import Config
    from alembic import command
    with engine.begin() as connection:
        assert connection.scalar(text('SELECT current_schema()')) == os.environ['PRACTICE_DESK_DB_SCHEMA']
        migration = Config('alembic.ini')
        migration.attributes['connection'] = connection
        command.upgrade(migration, 'head')
    yield engine
    engine.dispose()


@pytest.fixture
def engine(test_settings: Settings, postgres_test_engine) -> Iterator[Engine]:
    if postgres_test_engine is not None:
        with postgres_test_engine.begin() as conn:
            schema = os.environ['PRACTICE_DESK_DB_SCHEMA']
            assert conn.scalar(text('SELECT current_schema()')) == schema
            tables = ", ".join(f'"{schema}"."{table.name}"' for table in Base.metadata.sorted_tables)
            conn.execute(text(f"TRUNCATE {tables} CASCADE"))
        yield postgres_test_engine
        return
    engine = create_database_engine(test_settings.database_url)
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(test_settings: Settings, engine: Engine) -> Iterator[TestClient]:
    app = create_app(test_settings)
    app.state.engine.dispose()
    app.state.engine = engine
    app.state.session_factory = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False
    )
    with TestClient(app) as test_client:
        yield test_client
