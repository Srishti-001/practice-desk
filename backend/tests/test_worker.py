from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select

from app.config import Settings
from app.models import (
    ClientWorkspace,
    Document,
    DocumentStatus,
    Extraction,
    JobStatus,
    ProcessingJob,
    Firm,
)
from app.worker import claim_one_job, process_job_once, reclaim_expired_jobs, utcnow


def _job_session(
    engine,
    tmp_path,
    *,
    corrupt: bool = False,
    firm_id=None,
    client_id=None,
) -> tuple[object, Document, ProcessingJob]:
    from sqlalchemy.orm import sessionmaker

    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    firm = firm_id or uuid4()
    client = client_id or uuid4()
    if session.get(Firm, firm) is None:
        session.add(Firm(id=firm, name=f"Firm {firm}"))
        session.flush()
    if session.get(ClientWorkspace, client) is None:
        session.add(
            ClientWorkspace(
                id=client,
                firm_id=firm,
                name=f"Client {client}",
            )
        )
        session.flush()
    path = tmp_path / ("damaged.pdf" if corrupt else "text.pdf")
    if corrupt:
        fixture = (
            Path(__file__).parents[2]
            / "fixtures"
            / "04_OCR_And_Recovery"
            / "corrupted_invoice_expected_failure.pdf"
        )
        path.write_bytes(fixture.read_bytes())
    else:
        fixture = Path(__file__).parents[2] / "fixtures" / "04_OCR_And_Recovery" / "01_text_invoice.pdf"
        path.write_bytes(fixture.read_bytes())
    document = Document(
        id=uuid4(),
        firm_id=firm,
        client_id=client,
        original_filename=path.name,
        sha256="0" * 64,
        content_type="application/pdf",
        size_bytes=path.stat().st_size,
        page_count=1,
        stored_path=str(path),
        status=DocumentStatus.QUEUED,
    )
    session.add(document)
    session.flush()
    job = ProcessingJob(
        firm_id=firm,
        client_id=client,
        document_id=document.id,
        status=JobStatus.QUEUED,
        attempt_count=0,
        max_attempts=3,
    )
    session.add(job)
    session.commit()
    return session, document, job


def test_transient_failure_retries_then_recovers(
    engine,
    tmp_path,
) -> None:
    settings = Settings(
        database_url="sqlite://",
        secret_key="test",
        transient_fail_first_attempts=1,
        job_backoff_seconds=1,
        job_max_attempts=3,
    )
    db, document, original_job = _job_session(engine, tmp_path)
    job = claim_one_job(db, settings, "test-worker", utcnow())
    assert job is not None
    assert process_job_once(db, settings, job) is False
    db.refresh(job)
    assert job.status == JobStatus.QUEUED
    assert job.failure_stage == "extraction"
    assert job.attempt_count == 1

    db.refresh(job)
    job.next_attempt_at = utcnow() - timedelta(seconds=1)
    db.commit()
    job = claim_one_job(db, settings, "test-worker", utcnow())
    assert job is not None
    assert process_job_once(db, settings, job) is True
    db.refresh(job)
    db.refresh(document)
    assert job.status == JobStatus.SUCCEEDED
    assert document.status == DocumentStatus.READY
    db.close()


def test_extraction_is_idempotent_on_retry(
    engine,
    tmp_path,
) -> None:
    settings = Settings(
        database_url="sqlite://",
        secret_key="test",
        transient_fail_first_attempts=0,
        job_max_attempts=3,
    )
    db, document, _ = _job_session(engine, tmp_path)
    job = claim_one_job(db, settings, "test-worker", utcnow())
    assert job is not None
    assert process_job_once(db, settings, job) is True
    assert process_job_once(db, settings, job) is True

    first_count = len(
        db.scalars(
            select(Extraction).where(
                Extraction.document_id == document.id
            )
        ).all()
    )
    assert first_count == 1
    db.close()


def test_stale_processing_lease_is_reclaimed(
    engine,
    tmp_path,
) -> None:
    db, document, job = _job_session(engine, tmp_path)
    now = utcnow()
    job.status = JobStatus.PROCESSING
    job.lease_owner = "old-worker"
    job.lease_expires_at = now - timedelta(seconds=1)
    document.status = DocumentStatus.PROCESSING
    db.commit()

    reclaimed = reclaim_expired_jobs(db, now)
    db.refresh(job)
    db.refresh(document)
    assert reclaimed == 1
    assert job.status == JobStatus.QUEUED
    assert job.lease_owner is None
    assert document.status == DocumentStatus.QUEUED
    db.close()


def test_corrupt_document_fails_boundedly_without_blocking(
    engine,
    tmp_path,
) -> None:
    settings = Settings(
        database_url="sqlite://",
        secret_key="test",
        transient_fail_first_attempts=0,
        job_max_attempts=1,
    )
    db, document, _ = _job_session(engine, tmp_path, corrupt=True)
    job = claim_one_job(db, settings, "test-worker", utcnow())
    assert job is not None
    assert process_job_once(db, settings, job) is False
    db.refresh(job)
    db.refresh(document)
    assert job.status == JobStatus.FAILED
    assert job.failure_stage == "extraction"
    assert document.status == DocumentStatus.FAILED
    assert document.failure_stage == "extraction"
    db.close()


def test_per_firm_claim_cap(
    engine,
    tmp_path,
) -> None:
    settings = Settings(
        database_url="sqlite://",
        secret_key="test",
        per_firm_ocr_slots=1,
    )
    firm_a = uuid4()
    firm_b = uuid4()
    db_a, _, job_a = _job_session(
        engine, tmp_path, firm_id=firm_a, client_id=uuid4()
    )
    job_a.status = JobStatus.PROCESSING
    job_a.lease_expires_at = utcnow() + timedelta(seconds=300)
    db_a.commit()

    db_b, _, job_b = _job_session(
        engine, tmp_path, firm_id=firm_b, client_id=uuid4()
    )
    claimed = claim_one_job(db_b, settings, "test-worker", utcnow())
    assert claimed is not None
    assert claimed.firm_id == firm_b
    db_b.close()
    db_a.close()
