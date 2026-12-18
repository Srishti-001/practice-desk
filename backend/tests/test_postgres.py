from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Barrier
import time
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import ClientWorkspace, DocumentChunk, DocumentStatus, JobStatus, ProcessingJob
from app.worker import claim_one_job, process_job_once, reclaim_expired_jobs, utcnow
from test_worker import _job_session


@pytest.fixture(autouse=True)
def require_postgres(engine):
    if engine.dialect.name != 'postgresql':
        pytest.skip('Requires real PostgreSQL')


def test_skip_locked_claims_another_job(engine, tmp_path, test_settings):
    db1, _, job1 = _job_session(engine, tmp_path)
    db2, _, job2 = _job_session(engine, tmp_path)
    id1, id2 = job1.id, job2.id
    db1.close()
    db2.close()
    with Session(engine) as lock, Session(engine) as claimant:
        lock.scalar(select(ProcessingJob).where(ProcessingJob.id == id1).with_for_update())
        claimant.execute(text("SET LOCAL statement_timeout = '4000ms'"))
        job = claim_one_job(claimant, test_settings, 'skip-locked', utcnow())
        assert job.id == id2
    print('SKIP_LOCKED=PASS; locked job bypassed by independent connection')


def test_concurrent_firm_slot_cap(engine, tmp_path, test_settings):
    db1, _, job1 = _job_session(engine, tmp_path)
    firm = job1.firm_id
    db1.close()
    db2, _, _ = _job_session(engine, tmp_path, firm_id=firm)
    db2.close()
    barrier = Barrier(2)
    def claim(name):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            job = claim_one_job(session, test_settings, name, utcnow())
            return job.id if job else None
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(claim, ['worker-a', 'worker-b']))
    assert sum(item is not None for item in results) == 1
    print('PER_FIRM_CONCURRENT_CAP=PASS; two workers, one active slot')


def test_round_robin_fairness(engine, tmp_path, test_settings):
    db1, _, job1 = _job_session(engine, tmp_path)
    firm1 = job1.firm_id
    db1.close()
    db2, _, job2 = _job_session(engine, tmp_path)
    firm2 = job2.firm_id
    db2.close()
    db3, _, _ = _job_session(engine, tmp_path, firm_id=firm1)
    db3.close()
    with Session(engine) as db:
        settings = replace(test_settings, per_firm_ocr_slots=2)
        first = claim_one_job(db, settings, 'fair', utcnow())
        first_firm = first.firm_id
        first.status = JobStatus.SUCCEEDED
        db.commit()
        second = claim_one_job(db, settings, 'fair', utcnow())
        assert {first_firm, second.firm_id} == {firm1, firm2}
    print('PER_FIRM_FAIRNESS=PASS; both eligible firms serviced')


def test_expired_attempt_budget_and_stale_owner(engine, tmp_path, test_settings):
    db, document, _ = _job_session(engine, tmp_path)
    job = claim_one_job(db, test_settings, 'old', utcnow())
    old_id = job.id
    with Session(engine) as other:
        current = other.get(ProcessingJob, old_id)
        current.lease_owner = 'replacement'
        current.attempt_count += 1
        other.commit()
    assert process_job_once(db, test_settings, job) is False
    db.refresh(job)
    job.attempt_count = job.max_attempts
    job.lease_expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert reclaim_expired_jobs(db, utcnow()) == 1
    db.refresh(job)
    db.refresh(document)
    assert job.status == JobStatus.FAILED
    assert document.status == DocumentStatus.FAILED
    db.close()
    print('STALE_OWNER_FENCE=PASS; exhausted stale lease fails boundedly')


def test_atomic_index_visibility_and_idempotent_processing(engine, tmp_path, test_settings, monkeypatch):
    from app import worker
    db, document, _ = _job_session(engine, tmp_path)
    workspace_id, doc_id = document.client_id, document.id
    before = db.get(ClientWorkspace, workspace_id).index_version
    job = claim_one_job(db, test_settings, 'atomic', utcnow())
    original = worker.index_document
    observed = []
    def check_uncommitted(*args):
        count = original(*args)
        db.flush()
        with Session(engine) as reader:
            assert reader.get(ClientWorkspace, workspace_id).index_version == before
            assert reader.scalar(select(DocumentChunk).where(DocumentChunk.document_id == doc_id)) is None
            observed.append(True)
        return count
    monkeypatch.setattr(worker, 'index_document', check_uncommitted)
    assert process_job_once(db, test_settings, job)
    db.expire_all()
    assert db.get(ClientWorkspace, workspace_id).index_version == before + 1
    chunk_ids = list(db.scalars(select(DocumentChunk.id).where(DocumentChunk.document_id == doc_id)))
    assert chunk_ids and observed
    assert process_job_once(db, test_settings, job)
    db.expire_all()
    assert db.get(ClientWorkspace, workspace_id).index_version == before + 1
    assert list(db.scalars(select(DocumentChunk.id).where(DocumentChunk.document_id == doc_id))) == chunk_ids
    db.close()
    print('ATOMIC_INDEX_FLIP=PASS; IDEMPOTENT_REPROCESS=PASS')


def test_live_api_and_background_worker(engine, test_settings):
    from fastapi.testclient import TestClient
    from app.api import create_app
    from test_authz import sign_up, auth, create_workspace
    settings = replace(test_settings, worker_in_api_process=True)
    app = create_app(settings)
    try:
        with TestClient(app) as client:
            token, _, firm = sign_up(client, 'live@example.com', 'Live PostgreSQL')
            workspace = create_workspace(client, token, firm, 'Live workspace')
            prefix = f'/firms/{firm}/clients/{workspace}'
            fixture = Path(__file__).parents[2] / 'fixtures/04_OCR_And_Recovery/01_text_invoice.pdf'
            uploaded = client.post(prefix + '/documents', headers=auth(token),
                files={'files': ('invoice.pdf', fixture.read_bytes(), 'application/pdf')})
            assert uploaded.status_code == 202
            doc_id = uploaded.json()['documents'][0]['id']
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                response = client.get(prefix + '/documents/' + doc_id, headers=auth(token))
                if response.json()['status'] == 'Ready':
                    break
                time.sleep(.3)
            assert response.json()['status'] == 'Ready'
            assert client.get('/health').status_code == 200
            print('POSTGRES_API_WORKER=PASS; upload=202; background status=Ready; health=200')
    finally:
        app.state.engine.dispose()


def test_concurrent_documents_preserve_both_index_increments(engine, tmp_path, test_settings):
    db, document, _ = _job_session(engine, tmp_path)
    firm, workspace = document.firm_id, document.client_id
    document.sha256 = '1' * 64
    db.commit()
    before = db.get(ClientWorkspace, workspace).index_version
    db.close()
    db, _, _ = _job_session(engine, tmp_path, firm_id=firm, client_id=workspace)
    db.close()
    settings = replace(test_settings, per_firm_ocr_slots=2)
    jobs = []
    with Session(engine) as db:
        for i in range(2):
            job = claim_one_job(db, settings, f'index-{i}', utcnow())
            jobs.append(job.id)
    barrier = Barrier(2)
    def process(job_id):
        with Session(engine) as db:
            job = db.get(ProcessingJob, job_id)
            barrier.wait(timeout=10)
            return process_job_once(db, settings, job)
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert all(executor.map(process, jobs))
    with Session(engine) as db:
        assert db.get(ClientWorkspace, workspace).index_version == before + 2
    print('CONCURRENT_INDEX_INCREMENTS=PASS; version advanced by 2')
