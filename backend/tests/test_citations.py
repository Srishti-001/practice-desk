from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import select

from app.models import DocumentChunk
from test_authz import sign_up, auth, create_workspace, _add_member


@pytest.mark.parametrize('filename,mime', [
    ('01_text_invoice.pdf', 'application/pdf'),
    ('03_scanned_invoice.png', 'image/png'),
])
def test_original_page_highlights_and_tenant_authorization(client, filename, mime):
    owner, _, firm = sign_up(client, 'citations@example.com', 'Citations')
    workspace = create_workspace(client, owner, firm, 'Evidence')
    other_workspace = create_workspace(client, owner, firm, 'Other')
    prefix = f'/firms/{firm}/clients/{workspace}'
    path = Path(__file__).parents[2] / 'fixtures/04_OCR_And_Recovery' / filename
    response = client.post(prefix + '/documents', headers=auth(owner),
        files={'files': (filename, path.read_bytes(), mime)})
    assert response.status_code == 202
    document = response.json()['documents'][0]['id']
    assert client.post(prefix + f'/documents/{document}/extract', headers=auth(owner)).status_code == 200
    with client.app.state.session_factory() as db:
        chunk = db.scalar(select(DocumentChunk).where(DocumentChunk.document_id == UUID(document)))
        assert chunk is not None
        chunk_id = str(chunk.id)
    url = prefix + f'/citations/{chunk_id}'
    result = client.get(url, headers=auth(owner))
    assert result.status_code == 200
    detail = result.json()
    assert detail['page'] == 1 and detail['filename'] == filename
    assert detail['boxes'] and detail['passage']
    assert all(0 <= coordinate <= 1 for box in detail['boxes'] for coordinate in box)
    image = client.get(url + '/page', headers=auth(owner))
    assert image.status_code == 200 and image.content.startswith(b'\x89PNG')
    assert image.headers['cache-control'] == 'private, no-store'
    assert client.get(url).status_code == 401
    other, _, _ = sign_up(client, 'citation-outsider@example.com', 'Other firm')
    unassigned = _add_member(client, owner, firm, 'citation-unassigned@example.com', 'accountant')
    for suffix in ['', '/page']:
        assert client.get(url + suffix, headers=auth(other)).status_code == 404
        assert client.get(url + suffix, headers=auth(unassigned)).status_code == 403
        wrong_workspace = f'/firms/{firm}/clients/{other_workspace}/citations/{chunk_id}'
        assert client.get(wrong_workspace + suffix, headers=auth(owner)).status_code == 404
    assert client.delete(prefix + f'/documents/{document}', headers=auth(owner)).status_code == 204
    assert client.get(url, headers=auth(owner)).status_code == 404
    print(f'CITATION_VIEWER=PASS; type={mime}; page=1; highlights={len(detail["boxes"])}; unauthorized=401/403/404; deleted=404')
