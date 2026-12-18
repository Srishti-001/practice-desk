from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class DocumentRead(BaseModel):
    id: uuid.UUID
    original_filename: str
    sha256: str
    content_type: str
    size_bytes: int
    page_count: int | None
    status: str
    failure_stage: str | None = None
    error_message: str | None = None
    created_at: datetime
    duplicate: bool = False


class UploadAccepted(BaseModel):
    documents: list[DocumentRead]


class ExtractionRead(BaseModel):
    document_id: str
    pages: list[dict]
    tables: list[dict]
    structured_fields: dict
    warnings: list[dict]


class ChatRequest(BaseModel):
    query: str
    document_id: str | None = None
    top_k: int = 5
