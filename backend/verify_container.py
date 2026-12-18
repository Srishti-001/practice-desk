"""Verify a local container without printing authentication data or exceptions."""
import json
from pathlib import Path
import secrets
import time
import uuid

import httpx

ROOT = Path(__file__).resolve().parents[1]

def main():
    result = {}
    with httpx.Client(base_url='http://127.0.0.1:8003', trust_env=False, timeout=60) as client:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                if client.get('/health').status_code == 200: break
            except httpx.HTTPError: pass
            time.sleep(2)
        health = client.get('/health')
        health.raise_for_status()
        result['health_http'] = health.status_code
        response = client.post('/auth/signup', json={
            'email': 'docker-' + uuid.uuid4().hex + '@example.com',
            'password': secrets.token_urlsafe(32), 'display_name': 'Container verification',
            'firm_name': 'Docker verification'})
        response.raise_for_status()
        token = response.json()['access_token']
        firm = response.json()['firms'][0]['id']
        headers = {'Authorization':'Bearer ' + token}
        workspace = client.post(f'/firms/{firm}/clients', headers=headers, json={'name':'Fixture check'})
        workspace.raise_for_status()
        prefix = f'/firms/{firm}/clients/' + workspace.json()['id']
        fixture = ROOT / 'fixtures/04_OCR_And_Recovery/03_scanned_invoice.png'
        response = client.post(prefix + '/documents', headers=headers,
            files={'files':(fixture.name,fixture.read_bytes(),'image/png')})
        response.raise_for_status()
        result['upload_http'] = response.status_code
        document = response.json()['documents'][0]['id']
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            response = client.get(prefix + '/documents/' + document, headers=headers)
            response.raise_for_status()
            status = response.json()['status']
            if status in ('Ready','Failed'):break
            time.sleep(1)
        result['worker_status'] = status
        assert status == 'Ready'
        response = client.get(prefix + f'/documents/{document}/extraction',headers=headers)
        response.raise_for_status()
        extraction = response.json()
        result['ocr_method'] = extraction['pages'][0]['method']
        result['ocr_words'] = len(extraction['pages'][0]['words'])
        result['invoice_rows'] = len(extraction['structured_fields']['line_items'])
        assert result['ocr_method']=='ocr' and result['ocr_words'] > 0
        original = client.get(prefix + f'/documents/{document}/original',headers=headers)
        original.raise_for_status()
        assert original.content == fixture.read_bytes()
        result['original_bytes_preserved'] = True
        denied = client.get(prefix + f'/documents/{document}/original')
        assert denied.status_code == 401
        result['unauthenticated_http'] = 401
        duplicate = client.post(prefix+'/documents',headers=headers,
            files={'files':('renamed.png',fixture.read_bytes(),'image/png')})
        duplicate.raise_for_status()
        assert duplicate.json()['documents'][0]['duplicate']
        result['deduplication'] = 'PASS'
    (ROOT/'evaluation/runs/docker-local.json').write_text(json.dumps(result,indent=2))
    print('DOCKER_LOCAL=' + json.dumps(result))

if __name__=='__main__':
    try: main()
    except Exception as error:
        print('DOCKER_VERIFICATION_ERROR=' + type(error).__name__)
        raise SystemExit(1)
