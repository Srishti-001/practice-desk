from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_GEMINI_EMBEDDING_MODEL = "gemini-embedding-2"


def _read_bool_setting(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    normalized = value.strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value")


def load_project_environment(project_root: Path | None = None) -> None:
    root = project_root if project_root is not None else PROJECT_ROOT
    load_dotenv(dotenv_path=root / ".env", override=False)


load_project_environment()


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    access_token_ttl_seconds: int = 3600
    storage_dir: str = "./practice_desk_storage"
    max_upload_bytes: int = 20 * 1024 * 1024
    max_pdf_pages: int = 100
    max_pdfs_per_client: int = 50
    tesseract_cmd: str | None = None
    job_max_attempts: int = 3
    job_backoff_seconds: int = 5
    job_lease_seconds: int = 300
    per_firm_ocr_slots: int = 1
    transient_fail_first_attempts: int = 0
    rag_top_k: int = 5
    embedding_provider: str = "local"
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    worker_in_api_process: bool = False
    search_cache_max_entries: int = 1000
    search_cache_ttl_seconds: int = 600
    llm_prompt_version: str = "rag-prompt-v1"

    def __post_init__(self) -> None:
        if self.embedding_provider not in {"local", "gemini"}:
            raise ValueError("EMBEDDING_PROVIDER must be 'local' or 'gemini'")

    @classmethod
    def from_env(cls) -> Settings:
        secret_key = os.environ.get("PRACTICE_DESK_SECRET_KEY")
        if not secret_key:
            raise RuntimeError("PRACTICE_DESK_SECRET_KEY must be configured")

        embedding_provider = os.environ.get(
            "EMBEDDING_PROVIDER", "local"
        ).strip().casefold()
        if embedding_provider not in {"local", "gemini"}:
            raise ValueError("EMBEDDING_PROVIDER must be 'local' or 'gemini'")

        return cls(
            database_url=os.environ.get(
                "DATABASE_URL", "sqlite:///./practice_desk.db"
            ),
            secret_key=secret_key,
            access_token_ttl_seconds=int(
                os.environ.get("ACCESS_TOKEN_TTL_SECONDS", "3600")
            ),
            storage_dir=os.environ.get(
                "PRACTICE_DESK_STORAGE_DIR", "./practice_desk_storage"
            ),
            max_upload_bytes=int(
                os.environ.get("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024))
            ),
            max_pdf_pages=int(os.environ.get("MAX_PDF_PAGES", "100")),
            max_pdfs_per_client=int(
                os.environ.get("MAX_PDFS_PER_CLIENT", "50")
            ),
            tesseract_cmd=os.environ.get("TESSERACT_CMD") or None,
            job_max_attempts=int(os.environ.get("JOB_MAX_ATTEMPTS", "3")),
            job_backoff_seconds=int(os.environ.get("JOB_BACKOFF_SECONDS", "5")),
            job_lease_seconds=int(os.environ.get("JOB_LEASE_SECONDS", "300")),
            per_firm_ocr_slots=int(os.environ.get("PER_FIRM_OCR_SLOTS", "1")),
            transient_fail_first_attempts=int(
                os.environ.get("TRANSIENT_FAIL_FIRST_ATTEMPTS", "0")
            ),
            rag_top_k=int(os.environ.get("RAG_TOP_K", "5")),
            embedding_provider=embedding_provider,
            embedding_model=os.environ.get(
                "EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL
            ),
            worker_in_api_process=_read_bool_setting(
                "WORKER_IN_API_PROCESS"
            ),
            search_cache_max_entries=int(
                os.environ.get("SEARCH_CACHE_MAX_ENTRIES", "1000")
            ),
            search_cache_ttl_seconds=int(
                os.environ.get("SEARCH_CACHE_TTL_SECONDS", "600")
            ),
            llm_prompt_version=os.environ.get(
                "LLM_PROMPT_VERSION", "rag-prompt-v1"
            ),
        )
