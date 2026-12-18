# Cache and Upload-to-Search Sequence

## Cache design

Cache target: one reusable query embedding per search request.

Key fields:

- firm ID
- client ID
- normalized query
- document scope
- top-k
- workspace index version
- embedding model
- LLM model
- prompt version

Key = SHA-256 of these fields.

Bound: 1,000 entries per process. TTL: 600 seconds. Eviction: LRU.
Document Ready increments `index_version`; removal increments it and clears the
process cache. Response fields: `cache: HIT|MISS`, `compute_time_ms`.

The cache is process-local and not shared across API instances.

## Upload-to-search sequence

```mermaid
sequenceDiagram
  participant U as User
  participant F as Frontend
  participant A as FastAPI
  participant D as PostgreSQL
  participant S as Storage
  participant W as Worker

  U->>F: Select PDF/PNG/JPEG
  F->>A: POST multipart + bearer
  A->>A: Magic bytes + limits
  A->>S: Store bytes
  A->>D: Insert document + job
  A-->>F: 202 document/job
  W->>D: Claim job with lease
  W->>S: Read original
  W->>W: Extract text/tables/OCR
  W->>D: Transaction: extraction + chunks
  W->>D: Set indexed + Ready atomically
  U->>F: Ask question
  F->>A: POST chat
  A->>D: Ready chunks firm/client scope
  A->>A: RRF + top-k + cache
  A-->>F: Answer + validated citations
```
