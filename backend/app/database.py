from __future__ import annotations

from collections.abc import Generator
import os
import re

from fastapi import Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.engine import make_url


def create_database_engine(database_url: str) -> Engine:
    if not database_url.startswith("sqlite"):
        url = make_url(database_url).set(drivername="postgresql+psycopg")
        args = {"connect_timeout": 10}
        schema = os.environ.get("PRACTICE_DESK_DB_SCHEMA")
        if schema:
            if not re.fullmatch(r"pd_test_[a-f0-9]+", schema):
                raise ValueError("Invalid test schema")
        engine = create_engine(url, connect_args=args, pool_size=3,
                             max_overflow=0, pool_timeout=15,
                             pool_pre_ping=True, hide_parameters=True)
        if schema:
            @event.listens_for(engine, 'connect')
            def set_test_schema(connection, _record):
                # Supabase poolers may ignore the startup options parameter.
                with connection.cursor() as cursor:
                    cursor.execute(f'SET SESSION search_path TO "{schema}"')
                    cursor.execute('SELECT current_schema()')
                    if cursor.fetchone()[0] != schema:
                        raise RuntimeError('Test database schema isolation failed')
                connection.commit()
        return engine
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    if database_url in ("sqlite://", "sqlite:///:memory:"):
        engine = create_engine(
            database_url,
            connect_args=connect_args,
            poolclass=StaticPool,
            pool_pre_ping=True,
        )
    else:
        engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)

    if database_url.startswith("sqlite"):
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db(request: Request) -> Generator[Session, None, None]:
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


def _enable_sqlite_foreign_keys(connection, _record) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
