# High-Level Design

## 1. System diagram

```mermaid
flowchart LR
  Browser[React frontend]

  subgraph API["API process"]
    Auth[Bearer auth]
    AZ[Central firm + client authorization]
    Routes[Upload / status / extraction / chat]
  end

  subgraph Data["PostgreSQL"]
    Tenant[(Firms, users, memberships, workspaces)]
    Jobs[(Documents, processing jobs)]
    Index[(Extractions, chunks, chat history)]
  end

  subgraph Worker["Separate worker process"]
    Claim[Lease + SKIP LOCKED claim]
    Extract[PyMuPDF / pdfplumber / OCR]
    Chunk[Clause-aware chunking]
  end

  Storage[(Persistent document storage)]

  Browser --> Auth --> AZ --> Routes
  Routes --> Tenant
  Routes --> Jobs
  Routes --> Index
  Routes --> Storage
  Jobs --> Claim
  Claim --> Extract --> Storage
  Extract --> Chunk --> Index
  Index --> Retrieval[Lexical + vector RRF]
  Retrieval --> LLM[Gemini REST or extractive fallback]
  LLM --> Browser
```

Firm and client boundaries exist on every route and every database query:
`firm_id` and `client_id` are resolved by the central workspace dependency.
One firm's data, chat history, chunks and files are never shared with another.

## 2. Component architecture

- React/TypeScript/Tailwind frontend presents firm/client scope and calls REST APIs.
- FastAPI owns authentication, tenant authorization, uploads and read endpoints.
- SQLAlchemy/Alembic owns tenant, document, extraction, chunk and job records.
- PostgreSQL is the queue and metadata source of truth.
- A worker claims jobs and writes extraction/chunk output. It can run in the
  API process to share an embedding model, or as a separate process.
- Private filesystem/object storage holds original PDF/PNG/JPEG bytes.
- Retrieval combines lexical and deterministic 384-dimensional embeddings with RRF.
- Gemini is optional. The configured model defaults to `gemini-3.5-flash-lite`.
  If unavailable or failed, ranked extractive passages are returned.

## 3. Upload, processing and indexing

1. API validates magic bytes, file size, PDF page count and workspace PDF count.
2. It stores the bytes and creates a document plus one processing job; it returns 202.
3. Previously Ready documents remain accessible during processing.
4. Worker claims a leased job, extracts native text or uses OCR when configured.
5. Extraction and chunk/index writes are idempotent per document.
6. Document becomes Ready only after extraction/chunk records commit.
7. Chunk visibility requires `indexed=True`, document status Ready and the same firm/client scope.

## 4. Scaling assumptions

Planning assumptions, not measured production targets:

- 300 active firms; 5,000 accountant/client accounts.
- 500 peak active users.
- 3,000 documents/day; average 10 pages.
- 20% OCR share.
- 20 search/chat requests/second peak.

API instances, workers and database scale independently. Workers are stateful
only about one in-flight lease and must share persistent object storage.

## 5. Capacity and fairness

The queue uses PostgreSQL `FOR UPDATE SKIP LOCKED` in production code, with
round-robin firm selection and a configurable per-firm slot cap. SQLite tests
use equivalent ordered claiming without row-lock support.

Signals:

- Queue depth and oldest queued age, partitioned by firm.
- Processing lease age and reclaim count.
- Extraction and indexing failure/retry counts by stage.
- Ready latency p50/p95.
- Chat/search p50/p95.
- Cache HIT/MISS and retrieval compute time.
- Database pool wait, worker count and OCR duration.

## 6. Failure behavior

- Corrupt or unreadable extraction fails only that document.
- Retries are bounded and use exponential backoff.
- Stale Processing leases are reclaimed by the worker.
- Gemini/API outages fall back to ranked extractive passages.
- Missing Tesseract returns OCR-unavailable review flags, never guessed text.
- Index writes remain invisible until a transaction commits and Ready is set.

## 7. Storage and cost trade-offs

PostgreSQL stores metadata, jobs, extraction JSON, chat and chunk records.
Persistent volumes/object storage hold originals. Local filesystem and SQLite
are development defaults, not production-scale stores.

pgvector and full PostgreSQL FTS are planned for the deployed PostgreSQL design;
current M5 retrieval is portable Python lexical/vector RRF with a SQLAlchemy
chunk store. A PostgreSQL deployment should prefer managed FTS/pgvector, but
must measure memory and storage before adding a separate vector service.

## 8. Free-tier memory gate

API target: 200–350 MiB. Worker base: 180–300 MiB. OCR page and Tesseract:
additional 180–350 MiB. Hash embedding: negligible to moderate. A 512 MiB
worker is not assumed safe while OCR and embedding run together. OCR should
stay sequential until RSS measurements prove otherwise.
