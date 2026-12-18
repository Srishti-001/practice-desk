"""Seven user-approved demo groups, using real fixtures/model/OCR/PostgreSQL."""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID
import json

import pytest
from sqlalchemy import select, func

from app import retrieval
from app.models import Document, DocumentChunk, Extraction, ClientWorkspace, ProcessingJob, JobStatus, DocumentStatus
from app.worker import claim_one_job, process_job_once, reclaim_expired_jobs, utcnow
from test_authz import sign_up, auth, create_workspace, _add_member

ROOT = Path(__file__).parents[2]


def test_seven_real_fixture_demo_groups(client, engine, test_settings, monkeypatch):
    if engine.dialect.name != 'postgresql':
        pytest.skip('A6 requires real PostgreSQL')
    from fastembed import TextEmbedding
    from app.config import DEFAULT_EMBEDDING_MODEL
    import os
    model = TextEmbedding(model_name=DEFAULT_EMBEDDING_MODEL,
                          cache_dir=os.environ.get('FASTEMBED_CACHE_PATH'), threads=1)
    monkeypatch.setattr(retrieval, '_create_embedding_model', lambda _: model)
    monkeypatch.setenv('GEMINI_API_KEY', '')
    settings = replace(test_settings, embedding_model=DEFAULT_EMBEDDING_MODEL)
    owner, _, firm = sign_up(client, 'demo-a@example.com', 'A6 Firm A')
    foreign, _, firm_b = sign_up(client, 'demo-b@example.com', 'A6 Firm B')
    juniper = create_workspace(client, owner, firm, 'Juniper Transit')
    meridian = create_workspace(client, owner, firm, 'Meridian Venue Works')
    cedar = create_workspace(client, owner, firm, 'Cedar Fulfilment')
    foreign_workspace = create_workspace(client, foreign, firm_b, 'Independent firm')
    results = []
    docs = {}

    def prefix(workspace, tenant=firm):
        return f'/firms/{tenant}/clients/{workspace}'

    def upload(workspace, relative, token=owner, tenant=firm, name=None):
        path = ROOT / 'fixtures' / relative
        response = client.post(prefix(workspace, tenant) + '/documents', headers=auth(token),
            files={'files': (name or path.name, path.read_bytes(), 'application/octet-stream')})
        assert response.status_code == 202
        return response.json()['documents'][0]

    def drain():
        with client.app.state.session_factory() as db:
            for _ in range(30):
                job = claim_one_job(db, settings, 'a6-worker', utcnow())
                if job is None:
                    break
                assert process_job_once(db, settings, job)

    def payload(workspace, document):
        response = client.get(prefix(workspace) + f'/documents/{document}/extraction', headers=auth(owner))
        assert response.status_code == 200
        return response.json()

    def ask(workspace, query, document=None, token=owner, tenant=firm):
        response = client.post(prefix(workspace, tenant) + '/chat', headers=auth(token),
            json={'query':query, 'document_id':document, 'top_k':5})
        assert response.status_code == 200
        body = response.json()
        for citation in body['citations']:
            evidence = client.get(prefix(workspace, tenant) + '/citations/' + citation['chunk_id'], headers=auth(token))
            assert evidence.status_code == 200
            assert evidence.json()['document_id'] == citation['document_id']
        return body

    def scenario(number, name, action):
        try:
            output = action()
            result = {'scenario':number, 'name':name, 'status':'PASS', 'output':output}
        except Exception as exc:
            # Never persist exception text, request headers, or response bodies.
            result = {'scenario':number, 'name':name, 'status':'FAIL', 'error_type':type(exc).__name__}
        results.append(result)
        print('A6_RESULT=' + json.dumps(result), flush=True)
        (ROOT/'evaluation/runs/a6-scenarios.json').write_text(json.dumps(results,indent=2),encoding='utf-8')

    def extraction():
        for key, workspace, path in [
            ('text',juniper,'04_OCR_And_Recovery/01_text_invoice.pdf'),
            ('scan',juniper,'04_OCR_And_Recovery/03_scanned_invoice.png'),
            ('timber',juniper,'01_Juniper_Transit/02_timber_handwritten_scan.pdf'),
            ('steel_a',juniper,'01_Juniper_Transit/01_steel_tax_invoice.pdf'),
            ('steel_b',meridian,'02_Meridian_Venue_Works/01_steel_distributor_invoice.pdf'),
            ('registration',meridian,'02_Meridian_Venue_Works/03_manufacturer_registration_scan.pdf'),
            ('agreement',cedar,'03_Cedar_Fulfilment/02_vendor_agreement_24_pages.pdf')]:
            docs[key] = upload(workspace,path)['id']
        drain()
        text = payload(juniper,docs['text'])
        scan = payload(juniper,docs['scan'])
        timber = payload(juniper,docs['timber'])
        words = [w for p in timber['pages'] for w in p['words']]
        ambiguous = sum(bool(w.get('needs_review')) for w in words)
        assert text['structured_fields']['line_items']
        assert text['structured_fields']['reported_total']
        assert scan['pages'][0]['method'] == 'ocr' and scan['pages'][0]['words']
        assert ambiguous > 0
        with client.app.state.session_factory() as db:
            vectors = db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == UUID(docs['text']))).all()
            assert vectors and all(len(c.embedding['values']) == 384 for c in vectors)
        return {'text_rows':len(text['structured_fields']['line_items']),
                'reported_total':text['structured_fields']['reported_total'],
                'scan_words':len(scan['pages'][0]['words']),
                'scan_structured_rows':len(scan['structured_fields']['line_items']),
                'scan_reported_total':scan['structured_fields']['reported_total'],
                'timber_review_words':ambiguous,'embedding_dimensions':384,
                'limitation':'OCR scan row reconstruction and handwritten accuracy require review'}

    def clause():
        response = ask(cedar, 'What is the remedy deadline in calendar days?', docs['agreement'])
        # Inspect cited source passage, not just the answer truncation.
        details = [client.get(prefix(cedar)+'/citations/'+c['chunk_id'],headers=auth(owner)).json()
                   for c in response['citations']]
        found = [d for d in details if '14 calendar days' in ' '.join(d['passage'].split()) and d['page'] > 2]
        assert found
        unanswered = ask(cedar,'Who won the 2032 Nobel Prize for quantum biology?',docs['agreement'])
        assert unanswered['answer'] == retrieval.NO_ANSWER and not unanswered['citations']
        passage = ' '.join(found[0]['passage'].split())
        start = max(0, passage.find('14 calendar days')-70)
        return {'source_page':found[0]['page'], 'clause':passage[start:start+180],
                'unanswered':unanswered['answer'], 'mode':response['mode']}

    def concurrent_upload():
        new = upload(cedar,'03_Cedar_Fulfilment/01_cold_chain_service_notice.pdf')
        with client.app.state.session_factory() as db:
            pending = db.get(Document,UUID(new['id'])).status.value
        ready_answer = ask(juniper,'Invoice total',docs['text'])
        duplicate = upload(juniper,'04_OCR_And_Recovery/01_text_invoice.pdf',name='renamed.pdf')
        assert duplicate['duplicate'] and duplicate['id'] == docs['text']
        bad = ROOT / 'fixtures/04_OCR_And_Recovery/corrupted_invoice_expected_failure.pdf'
        rejected = client.post(prefix(cedar)+'/documents',headers=auth(owner),files={'files':('bad.pdf',bad.read_bytes(),'application/pdf')})
        assert rejected.status_code == 422 and ready_answer['citations']
        assert pending == 'Queued'
        drain()
        searchable = ask(cedar,'Service notice claims deadline',new['id'])
        assert searchable['citations']
        with client.app.state.session_factory() as db:
            duplicate_count = db.scalar(select(func.count()).select_from(Document).where(Document.client_id==UUID(juniper),Document.sha256==duplicate['sha256']))
        assert duplicate_count == 1
        return {'query_during_upload':ready_answer['cache'],'new_status_before':pending,
                'new_search_citations':len(searchable['citations']), 'duplicate_documents':duplicate_count,'bad_file_http':422}

    def recovery():
        doc = upload(foreign_workspace,'04_OCR_And_Recovery/01_text_invoice.pdf',foreign,firm_b)
        injected = replace(settings,transient_fail_first_attempts=1,job_backoff_seconds=1)
        with client.app.state.session_factory() as db:
            job = claim_one_job(db,injected,'retry-worker',utcnow())
            assert job.document_id == UUID(doc['id'])
            assert not process_job_once(db,injected,job)
            db.refresh(job)
            assert job.status == JobStatus.QUEUED and job.attempt_count==1
            job.next_attempt_at=utcnow()-timedelta(seconds=1)
            db.commit()
            job=claim_one_job(db,injected,'retry-worker',utcnow())
            assert process_job_once(db,injected,job)
            db.refresh(job)
            attempts=job.attempt_count
            # Demonstrate recovery of an abandoned claim on a real fixture.
            job.status=JobStatus.PROCESSING
            job.lease_owner='abandoned-worker'
            job.lease_expires_at=utcnow()-timedelta(seconds=1)
            db.get(Document,job.document_id).status=DocumentStatus.PROCESSING
            db.commit()
            assert reclaim_expired_jobs(db,utcnow())==1
            job=claim_one_job(db,settings,'replacement-worker',utcnow())
            assert process_job_once(db,settings,job)
            assert db.scalar(select(func.count()).select_from(Extraction).where(Extraction.document_id==UUID(doc['id'])))==1
        return {'injected_first_attempt':'Queued','recovered_attempt':attempts,'stale_reclaimed':1,'extraction_records':1,
                'fairness_evidence':'test_postgres::test_round_robin_fairness and concurrent slot cap in the same full suite'}

    def cache():
        query='Invoice subtotal handling amount due'
        first=ask(juniper,query,docs['text'])
        second=ask(juniper,query,docs['text'])
        assert first['cache']=='MISS' and second['cache']=='HIT'
        new=upload(juniper,'01_Juniper_Transit/03_safety_footwear_invoice.pdf')
        drain()
        after=ask(juniper,query,docs['text'])
        assert after['cache']=='MISS'
        remove=client.delete(prefix(juniper)+'/documents/'+new['id'],headers=auth(owner))
        assert remove.status_code==204
        removed=ask(juniper,query,docs['text'])
        assert removed['cache']=='MISS'
        return {'first':first['cache'],'repeat':second['cache'],'after_index_update':after['cache'],'after_delete':removed['cache']}

    def isolation():
        a=ask(juniper,'Who is the steel supplier and manufacturer?',docs['steel_a'])
        b=ask(meridian,'Who is the steel supplier and manufacturer?',docs['steel_b'])
        assert a['citations'] and b['citations']
        assert a['answer'] != b['answer']
        assert all(c['document_id']==docs['steel_a'] for c in a['citations'])
        assert all(c['document_id']==docs['steel_b'] for c in b['citations'])
        unassigned=_add_member(client,owner,firm,'a6-unassigned@example.com','accountant')
        assert client.get(prefix(juniper),headers=auth(unassigned)).status_code==403
        assert client.get(prefix(juniper),headers=auth(foreign)).status_code==404
        pending=upload(foreign_workspace,'03_Cedar_Fulfilment/01_cold_chain_service_notice.pdf',foreign,firm_b)
        with client.app.state.session_factory() as db:
            job=claim_one_job(db,settings,'foreign-worker',utcnow())
            assert job.document_id==UUID(pending['id'])
            assert db.get(Document,job.document_id).status==DocumentStatus.PROCESSING
        assert ask(juniper,'Steel supplier',docs['steel_a'])['citations']
        with client.app.state.session_factory() as db:
            job=db.get(ProcessingJob,job.id)
            assert process_job_once(db,settings,job)
        return {'juniper_answer':a['answer'],'meridian_answer':b['answer'],
                'unassigned_http':403,'cross_firm_http':404,'query_while_foreign_processing':'PASS'}

    def access():
        response=ask(juniper,'Invoice total',docs['text'])
        citation=response['citations'][0]['chunk_id']
        route=prefix(juniper)+'/citations/'+citation
        detail=client.get(route,headers=auth(owner)).json()
        assert detail['boxes']
        assert client.get(route+'/page',headers=auth(owner)).status_code==200
        assert client.get(route+'/page',headers=auth(foreign)).status_code==404
        member=_add_member(client,owner,firm,'a6-assigned@example.com','accountant')
        user=client.get('/auth/me',headers=auth(member)).json()['id']
        assert client.get(route,headers=auth(member)).status_code==403
        assert client.post(prefix(juniper)+'/assignments',headers=auth(owner),json={'user_id':user}).status_code==204
        assert client.get(route,headers=auth(member)).status_code==200
        assert client.delete(f'/firms/{firm}/members/{user}',headers=auth(owner)).status_code==204
        assert client.get(route,headers=auth(member)).status_code==404
        return {'highlight_boxes':len(detail['boxes']),'original_page_http':200,'before_assignment':403,'after_assignment':200,'after_removal':404}

    for number,name,action in [(1,'Extraction and OCR',extraction),(2,'Buried clause and no answer',clause),
        (3,'Upload, dedup and damaged file',concurrent_upload),(4,'Retry and stale recovery',recovery),
        (5,'Cache invalidation',cache),(6,'Tenant isolation and steel evidence',isolation),(7,'Citation and member access',access)]:
        scenario(number,name,action)
    (ROOT/'evaluation/runs/a6-scenarios.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    assert all(result['status']=='PASS' for result in results), 'See sanitized A6 scenario results'
