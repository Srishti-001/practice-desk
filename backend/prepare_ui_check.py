"""Create a disposable browser-check account; credentials stay in ignored local-data."""
import json
from pathlib import Path
import secrets
import time
import uuid
import httpx

root = Path(__file__).resolve().parents[1]

def main():
    account = {'email': f'ui-{uuid.uuid4().hex}@example.com', 'password': secrets.token_urlsafe(32)}
    with httpx.Client(base_url='http://127.0.0.1:8001', trust_env=False, timeout=60) as client:
        response = client.post('/auth/signup', json={**account, 'display_name': 'Browser check', 'firm_name': 'Browser verification'})
        response.raise_for_status()
        body = response.json()
        headers = {'Authorization': 'Bearer ' + body['access_token']}
        firm = body['firms'][0]['id']
        workspace = client.post(f'/firms/{firm}/clients', headers=headers, json={'name': 'Citation verification'})
        workspace.raise_for_status()
        client_id = workspace.json()['id']
        prefix = f'/firms/{firm}/clients/{client_id}'
        fixture = root / 'fixtures/04_OCR_And_Recovery/01_text_invoice.pdf'
        uploaded = client.post(prefix + '/documents', headers=headers,
            files={'files': ('text-invoice.pdf', fixture.read_bytes(), 'application/pdf')})
        uploaded.raise_for_status()
        document = uploaded.json()['documents'][0]['id']
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            status = client.get(prefix + '/documents/' + document, headers=headers).json()['status']
            if status == 'Ready': break
            time.sleep(.5)
        if status != 'Ready': raise RuntimeError('Worker did not finish')
        (root / 'local-data/ui-check.json').write_text(json.dumps({**account, 'firm':firm, 'user':body['user']['id']}))
        print('UI_FIXTURE=Ready; credentials saved privately')

if __name__ == '__main__':
    try: main()
    except Exception as exc:
        print('UI_PREPARATION_ERROR=' + type(exc).__name__)
        raise SystemExit(1)
