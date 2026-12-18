from __future__ import annotations

import time

from app.search_cache import SearchCache, build_cache_key


def test_cache_key_is_tenant_scoped_and_index_versioned() -> None:
    first = build_cache_key(
        firm_id="firm-a",
        client_id="client-a",
        normalized_query="invoice",
        document_scope="all",
        top_k=5,
        index_version=1,
        embedding_model="model-v1",
        llm_model="llm-v1",
    )
    tenant_b = build_cache_key(
        firm_id="firm-b",
        client_id="client-a",
        normalized_query="invoice",
        document_scope="all",
        top_k=5,
        index_version=1,
        embedding_model="model-v1",
        llm_model="llm-v1",
    )
    updated_index = build_cache_key(
        firm_id="firm-a",
        client_id="client-a",
        normalized_query="invoice",
        document_scope="all",
        top_k=5,
        index_version=2,
        embedding_model="model-v1",
        llm_model="llm-v1",
    )
    updated_embedding_model = build_cache_key(
        firm_id="firm-a",
        client_id="client-a",
        normalized_query="invoice",
        document_scope="all",
        top_k=5,
        index_version=1,
        embedding_model="model-v2",
        llm_model="llm-v1",
    )
    updated_embedding_provider = build_cache_key(
        firm_id="firm-a",
        client_id="client-a",
        normalized_query="invoice",
        document_scope="all",
        top_k=5,
        index_version=1,
        embedding_model="model-v1",
        embedding_provider="gemini",
        llm_model="llm-v1",
    )
    assert first != tenant_b
    assert first != updated_index
    assert first != updated_embedding_model
    assert first != updated_embedding_provider


def test_cache_enforces_lru_bound_and_ttl() -> None:
    cache = SearchCache(max_entries=2, ttl_seconds=1)
    cache.put("a", {"value": 1})
    cache.put("b", {"value": 2})
    cache.get("a")
    cache.put("c", {"value": 3})
    assert cache.get("b") is None
    assert cache.get("a")["value"] == 1

    short_cache = SearchCache(max_entries=2, ttl_seconds=0)
    short_cache.put("expired", {"value": True})
    time.sleep(0.01)
    assert short_cache.get("expired") is None
