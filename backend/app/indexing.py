from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import ClientWorkspace, Document, DocumentChunk, Extraction
from app.retrieval import (
    EmbeddingUnavailableError,
    chunk_extraction,
    embed_texts,
)


logger = logging.getLogger(__name__)


def index_document(
    db: Session,
    firm_id: UUID,
    client_id: UUID,
    document_id: UUID,
    embedding_model: str,
    embedding_provider: str = "local",
) -> int:
    extraction = db.scalar(
        select(Extraction).where(
            Extraction.firm_id == firm_id,
            Extraction.client_id == client_id,
            Extraction.document_id == document_id,
        )
    )
    if extraction is None:
        raise ValueError("Extraction not found")

    existing = db.scalars(
        select(DocumentChunk).where(
            DocumentChunk.firm_id == firm_id,
            DocumentChunk.client_id == client_id,
            DocumentChunk.document_id == document_id,
        )
    ).all()
    for chunk in existing:
        db.delete(chunk)
    db.flush()

    chunks = chunk_extraction(extraction.payload)
    try:
        embeddings = embed_texts(
            [chunk["text"] for chunk in chunks],
            embedding_model,
            embedding_provider,
            task="document",
        )
    except EmbeddingUnavailableError as error:
        logger.warning(
            "Embeddings unavailable for provider %s; indexing keyword-only (%s)",
            embedding_provider,
            type(error).__name__,
        )
        embeddings = [None] * len(chunks)
    created: list[DocumentChunk] = []
    for index, (chunk, embedding) in enumerate(
        zip(chunks, embeddings, strict=True)
    ):
        row = DocumentChunk(
            firm_id=firm_id,
            client_id=client_id,
            document_id=document_id,
            chunk_index=index,
            page_start=chunk["page_start"],
            page_end=chunk["page_end"],
            parent_section=chunk["parent_section"],
            text=chunk["text"],
            bbox=chunk["bbox"],
            text_anchor=chunk["text_anchor"],
            indexed=False,
            embedding=embedding,
        )
        db.add(row)
        db.flush()
        created.append(row)

    for index, row in enumerate(created):
        row.neighbor_before_id = created[index - 1].id if index > 0 else None
        row.neighbor_after_id = created[index + 1].id if index + 1 < len(created) else None
        row.indexed = True

    # An SQL increment cannot lose a concurrent document's version update.
    # Chunks, Ready state, and version are committed by the caller together.
    db.execute(update(ClientWorkspace).where(
        ClientWorkspace.id == client_id, ClientWorkspace.firm_id == firm_id,
    ).values(index_version=ClientWorkspace.index_version + 1))
    return len(created)
