from __future__ import annotations

import hashlib
import time
from collections import OrderedDict
from typing import Any


class SearchCache:
    def __init__(self, max_entries: int = 1000, ttl_seconds: int = 600) -> None:
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self._entries: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()

    def get(self, key: str) -> dict[str, Any] | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at <= time.monotonic():
            self._entries.pop(key, None)
            return None
        self._entries.move_to_end(key)
        return value

    def put(self, key: str, value: dict[str, Any]) -> None:
        self._entries[key] = (
            time.monotonic() + self.ttl_seconds,
            value,
        )
        self._entries.move_to_end(key)
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def clear(self) -> None:
        self._entries.clear()


def build_cache_key(
    *,
    firm_id: str,
    client_id: str,
    normalized_query: str,
    document_scope: str,
    top_k: int,
    index_version: int,
    embedding_model: str,
    llm_model: str,
    embedding_provider: str = "local",
    prompt_version: str = "rag-prompt-v1",
) -> str:
    raw = "\n".join([
        firm_id,
        client_id,
        normalized_query,
        document_scope,
        str(top_k),
        str(index_version),
        embedding_provider,
        embedding_model,
        llm_model,
        prompt_version,
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
