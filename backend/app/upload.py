from __future__ import annotations

import hashlib
import io
from pathlib import Path
from uuid import UUID

import fitz
from fastapi import HTTPException, UploadFile, status
from PIL import Image


class UploadValidation:
    def __init__(self, max_bytes: int, max_pages: int) -> None:
        self.max_bytes = max_bytes
        self.max_pages = max_pages

    async def read_and_validate(self, upload: UploadFile) -> tuple[bytes, str, int | None]:
        filename = upload.filename or "unnamed"
        data = await upload.read(self.max_bytes + 1)
        if len(data) > self.max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"{filename}: file exceeds {self.max_bytes} bytes",
            )
        if not data:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{filename}: file is empty",
            )

        content_type = self._detect_content_type(data)
        page_count = None
        if content_type == "application/pdf":
            try:
                with fitz.open(stream=data, filetype="pdf") as pdf:
                    page_count = pdf.page_count
                    if page_count < 1:
                        raise ValueError("no pages")
            except Exception as error:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{filename}: unreadable or corrupted PDF",
                ) from error
            if page_count > self.max_pages:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{filename}: PDF exceeds {self.max_pages} pages",
                )
        else:
            try:
                with Image.open(io.BytesIO(data)) as image:
                    image.verify()
            except Exception as error:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{filename}: unreadable or corrupted image",
                ) from error
        return data, content_type, page_count

    @staticmethod
    def _detect_content_type(data: bytes) -> str:
        if data.startswith(b"%PDF-"):
            return "application/pdf"
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type; upload PDF, PNG or JPEG",
        )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def store_document(
    storage_dir: str,
    firm_id: UUID,
    client_id: UUID,
    document_id: UUID,
    content_type: str,
    data: bytes,
) -> str:
    extension = {
        "application/pdf": ".pdf",
        "image/png": ".png",
        "image/jpeg": ".jpg",
    }[content_type]
    directory = Path(storage_dir) / str(firm_id) / str(client_id)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{document_id}{extension}"
    path.write_bytes(data)
    return str(path)
