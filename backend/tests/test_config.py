from __future__ import annotations

import os
from pathlib import Path

import pytest

from app import config


def test_project_env_file_is_optional(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    config.load_project_environment(tmp_path)

    assert "GEMINI_API_KEY" not in os.environ


def test_default_loader_reads_project_root_and_process_env_wins(
    tmp_path: Path,
    monkeypatch,
) -> None:
    (tmp_path / ".env").write_text(
        "GEMINI_API_KEY=local-test-key\nGEMINI_MODEL=gemini-test-model\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "host-test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    config.load_project_environment()

    assert os.environ["GEMINI_API_KEY"] == "host-test-key"
    assert os.environ["GEMINI_MODEL"] == "gemini-test-model"


def test_embedding_provider_and_single_process_worker_settings(
    monkeypatch,
) -> None:
    monkeypatch.setenv("PRACTICE_DESK_SECRET_KEY", "test-secret")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "GEMINI")
    monkeypatch.setenv("WORKER_IN_API_PROCESS", "true")

    settings = config.Settings.from_env()

    assert settings.embedding_provider == "gemini"
    assert settings.worker_in_api_process is True


def test_invalid_embedding_provider_is_rejected(monkeypatch) -> None:
    monkeypatch.setenv("PRACTICE_DESK_SECRET_KEY", "test-secret")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "unknown")

    with pytest.raises(
        ValueError,
        match="EMBEDDING_PROVIDER must be 'local' or 'gemini'",
    ):
        config.Settings.from_env()
