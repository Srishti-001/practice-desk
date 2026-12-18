from __future__ import annotations

import os
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone
from threading import Event

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.config import Settings
from app.database import create_database_engine, create_session_factory
from app.extraction import extract_document
from app.indexing import index_document
from app.models import (
    Document,
    Firm,
    DocumentStatus,
    Extraction,
    JobStatus,
    ProcessingJob,
)

_firm_cursor = 0


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def reclaim_expired_jobs(db: Session, now: datetime) -> int:
    jobs = db.scalars(
        select(ProcessingJob).where(
            ProcessingJob.status == JobStatus.PROCESSING,
            ProcessingJob.lease_expires_at.is_not(None),
            ProcessingJob.lease_expires_at <= now,
        ).with_for_update(skip_locked=True)
    ).all()
    for job in jobs:
        exhausted = job.attempt_count >= job.max_attempts
        job.status = JobStatus.FAILED if exhausted else JobStatus.QUEUED
        job.lease_owner = None
        job.lease_expires_at = None
        job.failure_stage = "extraction"
        job.error_message = "Lease expired; job reclaimed"
        job.next_attempt_at = now
        document = db.get(Document, job.document_id)
        if document is not None and document.status == DocumentStatus.PROCESSING:
            document.status = DocumentStatus.FAILED if exhausted else DocumentStatus.QUEUED
    db.commit()
    return len(jobs)


def claim_one_job(
    db: Session,
    settings: Settings,
    lease_owner: str,
    now: datetime,
) -> ProcessingJob | None:
    global _firm_cursor
    reclaim_expired_jobs(db, now)
    queued = db.scalars(
        select(ProcessingJob.firm_id)
        .where(
            ProcessingJob.status == JobStatus.QUEUED,
            ProcessingJob.next_attempt_at <= now,
        )
        .distinct()
    ).all()
    if not queued:
        return None

    queued.sort(key=str)
    start = _firm_cursor % len(queued)
    ordered = queued[start:] + queued[:start]
    job = None
    for selected_firm in ordered:
        # Serialize the per-firm slot check across worker processes.
        if db.bind.dialect.name == "postgresql":
            firm = db.scalar(select(Firm).where(Firm.id == selected_firm)
                             .with_for_update(skip_locked=True))
            if firm is None:
                db.rollback()
                continue
        active = db.scalar(select(func.count()).select_from(ProcessingJob).where(
            ProcessingJob.status == JobStatus.PROCESSING,
            ProcessingJob.firm_id == selected_firm,
            ProcessingJob.lease_expires_at > now,
        ))
        if active >= settings.per_firm_ocr_slots:
            db.rollback()
            continue
        job = db.scalar(select(ProcessingJob).where(
            ProcessingJob.status == JobStatus.QUEUED,
            ProcessingJob.next_attempt_at <= now,
            ProcessingJob.firm_id == selected_firm,
        ).order_by(ProcessingJob.created_at, ProcessingJob.id)
          .limit(1).with_for_update(skip_locked=True))
        if job is not None:
            _firm_cursor = (queued.index(selected_firm) + 1) % len(queued)
            break
        db.rollback()
    if job is None:
        db.rollback()
        return None

    job.status = JobStatus.PROCESSING
    job.lease_owner = lease_owner
    job.lease_expires_at = now + timedelta(seconds=settings.job_lease_seconds)
    job.max_attempts = settings.job_max_attempts
    job.attempt_count += 1
    job.updated_at = now
    document = db.get(Document, job.document_id)
    if document is not None:
        document.status = DocumentStatus.PROCESSING
    db.commit()
    db.refresh(job)
    return job


def process_job_once(
    db: Session,
    settings: Settings,
    job: ProcessingJob,
) -> bool:
    now = utcnow()
    expected_owner, expected_attempt = job.lease_owner, job.attempt_count
    job = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job.id)
                    .with_for_update().execution_options(populate_existing=True))
    if job is None:
        db.rollback()
        return False
    if job.status == JobStatus.SUCCEEDED:
        db.rollback()
        return True
    expiry = job.lease_expires_at
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if (job.status != JobStatus.PROCESSING or job.lease_owner != expected_owner
            or job.attempt_count != expected_attempt or expiry is None or expiry <= now):
        db.rollback()
        return False
    if settings.transient_fail_first_attempts > 0:
        if job.attempt_count <= settings.transient_fail_first_attempts:
            return _retry_or_fail(
                db,
                job,
                settings,
                "extraction",
                "Transient extraction failure (demo injection)",
            )

    document = db.get(Document, job.document_id)
    if document is None:
        return _retry_or_fail(
            db,
            job,
            settings,
            "extraction",
            "Document disappeared",
        )
    if not document.stored_path:
        return _retry_or_fail(
            db,
            job,
            settings,
            "extraction",
            "Stored file is missing",
        )

    try:
        payload = extract_document(
            document.id,
            document.stored_path,
            document.content_type,
        )
    except Exception as error:
        return _retry_or_fail(
            db,
            job,
            settings,
            "extraction",
            type(error).__name__,
        )

    try:
        existing = db.scalar(
            select(Extraction).where(
                Extraction.firm_id == job.firm_id,
                Extraction.client_id == job.client_id,
                Extraction.document_id == job.document_id,
            )
        )
        if existing is not None:
            db.delete(existing)
            db.flush()
        db.add(
            Extraction(
                firm_id=job.firm_id,
                client_id=job.client_id,
                document_id=job.document_id,
                payload=payload,
            )
        )
        db.flush()
        index_document(
            db,
            job.firm_id,
            job.client_id,
            job.document_id,
            settings.embedding_model,
            settings.embedding_provider,
        )
        document.status = DocumentStatus.READY
        document.failure_stage = None
        document.error_message = None
        job.status = JobStatus.SUCCEEDED
        job.failure_stage = None
        job.error_message = None
        job.lease_owner = None
        job.lease_expires_at = None
        job.updated_at = now
        db.commit()
        return True
    except Exception as error:
        db.rollback()
        return _retry_or_fail(
            db,
            job,
            settings,
            "indexing",
            type(error).__name__,
        )


def _retry_or_fail(
    db: Session,
    job: ProcessingJob,
    settings: Settings,
    stage: str,
    message: str,
) -> bool:
    now = utcnow()
    if job.attempt_count >= job.max_attempts:
        job.status = JobStatus.FAILED
        job.failure_stage = stage
        job.error_message = message
        job.lease_owner = None
        job.lease_expires_at = None
        job.updated_at = now
        document = db.get(Document, job.document_id)
        if document is not None:
            document.status = DocumentStatus.FAILED
            document.failure_stage = stage
            document.error_message = message
        db.commit()
        return False

    job.status = JobStatus.QUEUED
    job.failure_stage = stage
    job.error_message = message
    job.lease_owner = None
    job.lease_expires_at = None
    delay = settings.job_backoff_seconds * (2 ** max(job.attempt_count - 1, 0))
    job.next_attempt_at = now + timedelta(seconds=delay)
    job.updated_at = now
    document = db.get(Document, job.document_id)
    if document is not None:
        document.status = DocumentStatus.QUEUED
    db.commit()
    return False


def run_worker(
    settings: Settings | None = None,
    poll_seconds: float = 1.0,
    stop_event: Event | None = None,
) -> None:
    settings = settings or Settings.from_env()
    engine = create_database_engine(settings.database_url)
    lease_owner = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4()}"

    try:
        session_factory = create_session_factory(engine)
        with session_factory() as db:
            while stop_event is None or not stop_event.is_set():
                job = claim_one_job(db, settings, lease_owner, utcnow())
                if job is None:
                    if stop_event is None:
                        time.sleep(poll_seconds)
                    else:
                        stop_event.wait(poll_seconds)
                    continue
                process_job_once(db, settings, job)
    finally:
        engine.dispose()
