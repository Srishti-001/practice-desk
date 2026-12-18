from __future__ import annotations

import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from threading import Barrier, Event
from sqlalchemy import select
import urllib.error
import urllib.request
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import api as api_module
from app import indexing as indexing_module
from app import retrieval as retrieval_module
from app.config import DEFAULT_GEMINI_MODEL, Settings
from app.retrieval import (
    EmbeddingUnavailableError,
    NO_ANSWER,
    call_gemini,
    chunk_extraction,
    cosine,
    embedding_matches,
    embed_text,
    embed_texts,
    reciprocal_rank_fusion,
)
from app.conflicts import detect_conflict
from app.models import DocumentChunk


def _signup_and_workspace(client: TestClient, email: str, firm: str, workspace: str) -> tuple[dict, str, str]:
    signup = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "a-long-test-password",
            "display_name": email.split("@", 1)[0],
            "firm_name": firm,
        },
    )
    assert signup.status_code == 201
    body = signup.json()
    firm_id = body["firms"][0]["id"]
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    created = client.post(
        f"/firms/{firm_id}/clients",
        headers=headers,
        json={"name": workspace},
    )
    assert created.status_code == 201
    return body, firm_id, created.json()["id"]


def _upload_indexed_invoice(
    client: TestClient,
    headers: dict[str, str],
    firm_id: str,
    workspace_id: str,
) -> str:
    fixture = (
        Path(__file__).parents[2]
        / "fixtures"
        / "04_OCR_And_Recovery"
        / "01_text_invoice.pdf"
    )
    upload = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=headers,
        files=[("files", ("text-invoice.pdf", fixture.read_bytes(), "application/pdf"))],
    )
    assert upload.status_code == 202
    document_id = upload.json()["documents"][0]["id"]
    extracted = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extract",
        headers=headers,
    )
    assert extracted.status_code == 200
    return document_id


def test_clause_chunks_preserve_pages_and_neighbor_context() -> None:
    payload = {
        "pages": [
            {"page": 1, "transcription": "Opening section\nSome general terms"},
            {
                "page": 12,
                "transcription": (
                    "Clause 7.4 Temperature-controlled shipment\n"
                    "Claims must be filed within forty-eight hours."
                ),
            },
        ],
        "tables": [],
    }
    chunks = chunk_extraction(payload)
    assert len(chunks) >= 1
    clause = next(
        chunk for chunk in chunks
        if "Clause 7.4" in chunk["text"] or "forty-eight" in chunk["text"]
    )
    assert clause["page_start"] == 12
    assert clause["page_end"] == 12
    assert "Clause" in clause["parent_section"] or clause["parent_section"]


def test_rrf_combines_lexical_and_vector_rankings() -> None:
    ranked = reciprocal_rank_fusion(
        [("lexical", 5), ("both", 4)],
        [("both", 0.9), ("vector", 0.8)],
    )
    assert "both" in ranked
    assert len(ranked) == 3


def test_embeddings_keep_model_identity_and_reject_mixed_vectors() -> None:
    embedding = embed_text("same meaning", "model-a")
    other_model = embed_text("same meaning", "model-b")

    assert embedding["model"] == "model-a"
    assert embedding["dimensions"] == 384
    assert cosine(embedding, embedding) == 1.0
    assert cosine(embedding, other_model) == 0.0
    hosted_embedding = {**embedding, "provider": "gemini"}
    assert cosine(embedding, hosted_embedding) == 0.0
    assert embedding_matches(embedding, "local", "model-a")
    assert not embedding_matches(hosted_embedding, "local", "model-a")


def test_gemini_embedding_uses_query_format_and_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")
    requests = []

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self) -> bytes:
            return json.dumps({
                "embedding": {"values": [0.25, -0.5]},
            }).encode()

    def fake_urlopen(request, timeout):
        requests.append(request)
        assert timeout == 15
        return FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    embedding = embed_text(
        "find the claim deadline",
        provider="gemini",
    )
    document_embedding = embed_texts(
        ["claim deadline language"],
        provider="gemini",
    )[0]

    request = requests[0]
    request_body = json.loads(request.data)
    assert request.full_url.endswith(
        "/models/gemini-embedding-2:embedContent"
    )
    assert request_body["content"]["parts"][0]["text"] == (
        "task: search result | query: find the claim deadline"
    )
    assert request_body["output_dimensionality"] == 768
    document_body = json.loads(requests[1].data)
    assert document_body["content"]["parts"][0]["text"] == (
        "title: none | text: claim deadline language"
    )
    assert embedding == {
        "provider": "gemini",
        "model": "gemini-embedding-2",
        "dimensions": 2,
        "values": [0.25, -0.5],
    }
    assert document_embedding["model"] == "gemini-embedding-2"


def test_gemini_embedding_without_key_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(EmbeddingUnavailableError):
        embed_text("query", provider="gemini")


def test_embedding_model_initialization_is_single_flight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created_models = []

    @lru_cache(maxsize=1)
    def create_model(model_name: str) -> object:
        created_models.append(model_name)
        time.sleep(0.02)
        return object()

    monkeypatch.setattr(retrieval_module, "_create_embedding_model", create_model)
    barrier = Barrier(8)

    def load_model() -> object:
        barrier.wait(timeout=2)
        return retrieval_module._load_embedding_model("single-flight-test")

    with ThreadPoolExecutor(max_workers=8) as executor:
        models = list(executor.map(lambda _index: load_model(), range(8)))

    assert created_models == ["single-flight-test"]
    assert all(model is models[0] for model in models)


def test_api_worker_lifecycle_is_controlled_by_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker_started = Event()

    def fake_worker(settings: Settings, stop_event: Event) -> None:
        assert settings.worker_in_api_process
        worker_started.set()
        stop_event.wait(timeout=2)

    monkeypatch.setattr(api_module, "run_worker", fake_worker)
    settings = Settings(
        database_url="sqlite://",
        secret_key="test-worker-lifecycle-key",
        worker_in_api_process=True,
    )
    app = api_module.create_app(settings)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert worker_started.wait(timeout=1)

    assert not app.state.worker_thread.is_alive()


def test_indexing_keeps_chunks_when_embeddings_are_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_module, "call_gemini", lambda _query, _evidence: None)
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "keyword-index@example.com",
        "Keyword Index Firm",
        "Keyword Index Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    def unavailable(*_args, **_kwargs):
        raise EmbeddingUnavailableError("model unavailable")

    monkeypatch.setattr(indexing_module, "embed_texts", unavailable)
    document_id = _upload_indexed_invoice(client, headers, firm_id, workspace_id)

    with client.app.state.session_factory() as db:
        chunks = db.scalars(
            select(DocumentChunk).where(
                DocumentChunk.document_id == UUID(document_id)
            )
        ).all()

    assert chunks
    assert all(chunk.indexed for chunk in chunks)
    assert all(chunk.embedding is None for chunk in chunks)

    response = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "invoice", "document_id": document_id, "top_k": 5},
    )
    assert response.status_code == 200
    assert response.json()["retrieval_mode"] == "keyword_only"


def test_chat_labels_keyword_only_fallback_when_query_embedding_fails(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_module, "call_gemini", lambda _query, _evidence: None)
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "keyword-chat@example.com",
        "Keyword Chat Firm",
        "Keyword Chat Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    document_id = _upload_indexed_invoice(client, headers, firm_id, workspace_id)

    def unavailable(*_args, **_kwargs):
        raise EmbeddingUnavailableError("model unavailable")

    monkeypatch.setattr(api_module, "embed_text", unavailable)
    response = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "invoice", "document_id": document_id, "top_k": 5},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["retrieval_mode"] == "keyword_only"
    assert body["fallback"] is True
    assert body["citations"]


def test_extract_route_reindexes_embeddings_from_an_old_model(
    client: TestClient,
) -> None:
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "embedding-reindex@example.com",
        "Embedding Firm",
        "Embedding Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    document_id = _upload_indexed_invoice(client, headers, firm_id, workspace_id)

    with client.app.state.session_factory() as db:
        chunk = db.scalar(
            select(DocumentChunk).where(
                DocumentChunk.document_id == UUID(document_id)
            )
        )
        assert chunk is not None
        chunk.embedding = {
            "model": "sha256-hash-384-v1",
            "dimensions": 384,
            "values": [1.0] + [0.0] * 383,
        }
        db.commit()

    response = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extract",
        headers=headers,
    )
    assert response.status_code == 200

    with client.app.state.session_factory() as db:
        reindexed = db.scalar(
            select(DocumentChunk).where(
                DocumentChunk.document_id == UUID(document_id)
            )
        )
        assert reindexed is not None
        assert reindexed.embedding["model"] == client.app.state.settings.embedding_model


def test_conflict_detection_reports_both_document_citations() -> None:
    conflict = detect_conflict([
        {
            "chunk_id": "a",
            "document_id": "doc-a",
            "page_start": 2,
            "text": "The claim deadline is 48 hours.",
        },
        {
            "chunk_id": "b",
            "document_id": "doc-b",
            "page_start": 14,
            "text": "The agreement states claims expire in 30 days.",
        },
    ])
    assert conflict is not None
    assert conflict["kind"] == "possible_conflict"
    assert len(conflict["citations"]) == 2


def test_chat_ready_document_citation_and_no_answer(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_module, "call_gemini", lambda _query, _evidence: None)
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "rag-owner@example.com",
        "RAG Firm",
        "RAG Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    fixture = (
        Path(__file__).parents[2]
        / "fixtures"
        / "04_OCR_And_Recovery"
        / "01_text_invoice.pdf"
    )
    upload = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=headers,
        files=[("files", ("text-invoice.pdf", fixture.read_bytes(), "application/pdf"))],
    )
    assert upload.status_code == 202
    document_id = upload.json()["documents"][0]["id"]

    extracted = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extract",
        headers=headers,
    )
    assert extracted.status_code == 200

    unsupported = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "A completely unrelated lunar mineral quota", "top_k": 5},
    )
    assert unsupported.status_code == 200
    assert unsupported.json()["answer"] == NO_ANSWER
    assert unsupported.json()["citations"] == []

    supported = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "invoice", "top_k": 5, "document_id": document_id},
    )
    assert supported.status_code == 200
    assert supported.json()["answer"]


def test_call_gemini_uses_default_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    requested_urls = []

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self) -> bytes:
            return json.dumps({
                "candidates": [{
                    "content": {
                        "parts": [{
                            "text": json.dumps({
                                "answer": "OK",
                                "chunk_ids": ["chunk-1"],
                            }),
                        }],
                    },
                }],
            }).encode()

    def fake_urlopen(request, timeout):
        requested_urls.append(request.full_url)
        assert timeout == 10
        return FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    result = call_gemini("test query", [{
        "chunk_id": "chunk-1",
        "document_id": "doc-1",
        "page_start": 1,
        "parent_section": None,
        "text": "Test evidence.",
    }])

    assert DEFAULT_GEMINI_MODEL == "gemini-3.5-flash-lite"
    assert requested_urls == [
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-3.5-flash-lite:generateContent"
    ]
    assert result is not None
    assert result["answer"] == "OK"


@pytest.mark.parametrize("failure", ["invalid-key", "timeout"])
def test_chat_returns_explicit_extractive_fallback_on_gemini_failure(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        f"fallback-{failure}@example.com",
        "Fallback Firm",
        "Fallback Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    document_id = _upload_indexed_invoice(
        client, headers, firm_id, workspace_id
    )
    monkeypatch.setenv("GEMINI_API_KEY", "invalid-test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    def fail_request(request, timeout):
        if failure == "invalid-key":
            raise urllib.error.HTTPError(
                request.full_url,
                400,
                "Bad Request",
                {},
                io.BytesIO(b'{"error":{"message":"API key not valid"}}'),
            )
        raise TimeoutError("simulated timeout")

    monkeypatch.setattr(urllib.request, "urlopen", fail_request)
    response = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={
            "query": "invoice",
            "document_id": document_id,
            "top_k": 5,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "extractive"
    assert body["fallback"] is True
    assert body["answer"].startswith("Evidence: ")
    assert body["citations"]


def test_chat_filters_unretrieved_gemini_citation_ids(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "citation-validation@example.com",
        "Citation Validation Firm",
        "Citation Validation Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    _upload_indexed_invoice(client, headers, firm_id, workspace_id)
    retrieved_ids: set[str] = set()

    def fake_gemini(_query: str, evidence: list[dict]) -> dict:
        retrieved_ids.update(item["chunk_id"] for item in evidence)
        return {
            "answer": "Supported response.",
            "chunk_ids": [evidence[0]["chunk_id"], "not-retrieved"],
            "mode": "gemini",
        }

    monkeypatch.setattr(api_module, "call_gemini", fake_gemini)
    response = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "invoice", "top_k": 5},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "gemini"
    assert body["fallback"] is False
    assert body["citations"]
    assert all(citation["chunk_id"] in retrieved_ids for citation in body["citations"])
    assert "not-retrieved" not in {
        citation["chunk_id"] for citation in body["citations"]
    }


def test_chat_history_cross_firm_is_denied(client: TestClient) -> None:
    owner_a, firm_a, workspace_a = _signup_and_workspace(
        client,
        "rag-firm-a@example.com",
        "RAG Firm A",
        "Client A",
    )
    owner_b, _, _ = _signup_and_workspace(
        client,
        "rag-firm-b@example.com",
        "RAG Firm B",
        "Client B",
    )
    headers_a = {"Authorization": f"Bearer {owner_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {owner_b['access_token']}"}

    denied = client.get(
        f"/firms/{firm_a}/clients/{workspace_a}/chat",
        headers=headers_b,
    )
    assert denied.status_code == 404
    assert client.get(
        f"/firms/{firm_a}/clients/{workspace_a}/chat",
        headers=headers_a,
    ).status_code == 200


def test_repeat_chat_cache_hit_and_document_removal_invalidation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_module, "call_gemini", lambda _query, _evidence: None)
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "cache-owner@example.com",
        "Cache Firm",
        "Cache Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    fixture = (
        Path(__file__).parents[2]
        / "fixtures"
        / "04_OCR_And_Recovery"
        / "01_text_invoice.pdf"
    )
    upload = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=headers,
        files=[("files", ("cache.pdf", fixture.read_bytes(), "application/pdf"))],
    )
    assert upload.status_code == 202
    document_id = upload.json()["documents"][0]["id"]
    extracted = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/extract",
        headers=headers,
    )
    assert extracted.status_code == 200

    first = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "  Invoice  ", "top_k": 5, "document_id": document_id},
    )
    assert first.status_code == 200
    assert first.json()["cache"] == "MISS"
    assert isinstance(first.json()["compute_time_ms"], (int, float))

    second = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "invoice", "top_k": 5, "document_id": document_id},
    )
    assert second.status_code == 200
    assert second.json()["cache"] == "HIT"

    removed = client.delete(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}",
        headers=headers,
    )
    assert removed.status_code == 204

    after_removal = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/chat",
        headers=headers,
        json={"query": "invoice", "top_k": 5, "document_id": document_id},
    )
    assert after_removal.status_code == 200
    assert after_removal.json()["answer"] == NO_ANSWER
    assert after_removal.json()["cache"] == "MISS"


def test_original_document_link_is_tenant_authorized(
    client: TestClient,
) -> None:
    owner, firm_id, workspace_id = _signup_and_workspace(
        client,
        "original-owner@example.com",
        "Original Firm",
        "Original Client",
    )
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    fixture = (
        Path(__file__).parents[2]
        / "fixtures"
        / "04_OCR_And_Recovery"
        / "01_text_invoice.pdf"
    )
    upload = client.post(
        f"/firms/{firm_id}/clients/{workspace_id}/documents",
        headers=headers,
        files=[("files", ("original.pdf", fixture.read_bytes(), "application/pdf"))],
    )
    assert upload.status_code == 202
    document_id = upload.json()["documents"][0]["id"]

    allowed = client.get(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/original",
        headers=headers,
    )
    assert allowed.status_code == 200
    assert allowed.headers["content-type"].startswith("application/pdf")

    other_owner, _, _ = _signup_and_workspace(
        client,
        "original-other@example.com",
        "Other Original Firm",
        "Other Client",
    )
    other_headers = {"Authorization": f"Bearer {other_owner['access_token']}"}
    denied = client.get(
        f"/firms/{firm_id}/clients/{workspace_id}/documents/{document_id}/original",
        headers=other_headers,
    )
    assert denied.status_code == 404
