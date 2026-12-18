from __future__ import annotations

import io
import re
from difflib import SequenceMatcher
from pathlib import Path
from uuid import UUID

import pymupdf
from PIL import Image
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz import WorkspaceAccess, get_workspace_access
from app.database import get_db
from app.models import Document, DocumentChunk, DocumentStatus, Extraction

router = APIRouter(prefix='/firms/{firm_id}/clients/{client_id}/citations')


def evidence(db, access, chunk_id):
    row = db.execute(select(DocumentChunk, Document).join(Document,
        Document.id == DocumentChunk.document_id).where(
        DocumentChunk.id == chunk_id,
        DocumentChunk.firm_id == access.firm_id,
        DocumentChunk.client_id == access.client_id,
        Document.firm_id == access.firm_id,
        Document.client_id == access.client_id,
        DocumentChunk.indexed.is_(True), Document.status == DocumentStatus.READY,
    )).first()
    if row is None or not row[1].stored_path or not Path(row[1].stored_path).is_file():
        raise HTTPException(404, 'Citation source unavailable; run the query again')
    return row


def page_details(db, chunk, document):
    words = []
    if document.content_type == 'application/pdf':
        with pymupdf.open(document.stored_path) as pdf:
            if not 1 <= chunk.page_start <= pdf.page_count:
                raise HTTPException(404, 'Citation page unavailable')
            page = pdf[chunk.page_start - 1]
            width, height = page.rect.width, page.rect.height
            # The extraction uses unrotated PDF coordinates; transform for display.
            for word in page.get_text('words'):
                rect = pymupdf.Rect(word[:4]) * page.rotation_matrix
                words.append({'text': word[4], 'bbox': [rect.x0/width, rect.y0/height,
                                                       rect.x1/width, rect.y1/height]})
    if not words:
        extraction = db.scalar(select(Extraction).where(
            Extraction.document_id == document.id,
            Extraction.firm_id == document.firm_id,
            Extraction.client_id == document.client_id))
        if extraction:
            page = next((p for p in extraction.payload.get('pages', [])
                         if p['page'] == chunk.page_start), {})
            words = page.get('words', [])
    normalize = lambda value: re.sub(r'\W+', '', value.casefold())
    source = [(normalize(str(word['text'])), word['bbox']) for word in words]
    source = [(token, box) for token, box in source if token and box]
    target = [normalize(word) for word in chunk.text.split()]
    target = [word for word in target if word]
    boxes = []
    for match in SequenceMatcher(None, [word for word, _ in source], target, autojunk=False).get_matching_blocks():
        if match.size >= 2 or (len(target) == 1 and match.size == 1):
            boxes.extend(box for _, box in source[match.a:match.a + match.size])
    return boxes


@router.get('/{chunk_id}')
def citation(chunk_id: UUID, access: WorkspaceAccess = Depends(get_workspace_access),
             db: Session = Depends(get_db)):
    chunk, document = evidence(db, access, chunk_id)
    return {'chunk_id': str(chunk.id), 'document_id': str(document.id),
            'filename': document.original_filename, 'page': chunk.page_start,
            'passage': chunk.text, 'boxes': page_details(db, chunk, document)}


@router.get('/{chunk_id}/page')
def citation_page(chunk_id: UUID, access: WorkspaceAccess = Depends(get_workspace_access),
                  db: Session = Depends(get_db)):
    chunk, document = evidence(db, access, chunk_id)
    if document.content_type == 'application/pdf':
        with pymupdf.open(document.stored_path) as pdf:
            if not 1 <= chunk.page_start <= pdf.page_count:
                raise HTTPException(404, 'Citation page unavailable')
            page = pdf[chunk.page_start - 1]
            scale = min(2, 2000 / max(page.rect.width, page.rect.height))
            data = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes('png')
    else:
        with Image.open(document.stored_path) as image:
            image.thumbnail((2000, 2000))
            output = io.BytesIO()
            image.convert('RGB').save(output, format='PNG')
            data = output.getvalue()
    return Response(data, media_type='image/png', headers={'Cache-Control': 'private, no-store'})
