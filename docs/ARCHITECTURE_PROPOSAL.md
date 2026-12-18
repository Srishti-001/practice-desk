# Practice Desk architecture and repository proposal

**Stage:** M0 architecture proposal; M1 identity/workspace backend is now
implemented. Document processing, retrieval, frontend and deployment remain
planned, and nothing is deployed.

## Decisions and boundaries

- Keep the requested stack: React + TypeScript + Tailwind + Vite; FastAPI;
  SQLAlchemy/Alembic; PostgreSQL; PyMuPDF; Tesseract via pytesseract; PostgreSQL
  full-text search plus pgvector; and a server-side Gemini integration with an
  extractive fallback.
- Use a PostgreSQL jobs table and a separate worker process rather than Redis
  or Celery. This reuses the database already required for tenant and index
  data and avoids another always-on service.
- Keep inference/OCR out of API request handlers. The API streams/stores a
  validated upload, commits its job, and returns 202. A worker does extraction
  and indexing independently.
- Keep the three numbered fixture directories mapped to three separate client
  workspaces. `04_OCR_And_Recovery` is shared evaluation input, not a client.

## Proposed system

```mermaid
flowchart LR
  Browser[React client]
  API[FastAPI API]
  Auth[Central authz scope\nfirm_id + client_id]
  DB[(PostgreSQL\nusers / firms / clients\njobs / documents / chunks)]
  Store[(Private file storage)]
  Queue[Postgres job queue\nleases / retries]
  Worker[Separate worker process]
  Extract[PyMuPDF text + words\nPDF table detection]
  OCR[Tesseract OCR\nonly when needed]
  Embed[Local small embedding model]
  Search[FTS/BM25 + pgvector\nRRF]
  Gemini[Gemini API\nserver-side key]
  Evidence[Validated citations\nor extractive fallback]

  Browser --> API --> Auth
  Auth --> DB
  API --> Store
  API --> Queue
  Queue --> Worker
  Worker --> Store
  Worker --> Extract
  Extract --> OCR
  Worker --> Embed
  Worker --> DB
  DB --> Search
  Browser --> API
  API --> Search
  Search --> Gemini
  Gemini --> Evidence
  Search --> Evidence
  Evidence --> API --> Browser
```

Tenant boundary: every browser request is resolved to one authenticated
membership and one permitted workspace. Every document, job, extraction,
chunk, chat, cache entry, search and citation lookup carries both firm and
client IDs. A client switch creates a new scoped request and chat context.
Database foreign keys should include tenant keys where practical; the central
authorization dependency and tenant-scoped query helper remain mandatory even
when database row-level security is added.

## Request and indexing path

1. Authenticate the user; resolve role, firm and workspace assignment in one
   central dependency. Reject missing or unauthorized scope before touching
   tenant resources.
2. Stream an upload to private storage while enforcing the proposed 20 MiB
   file limit. Validate actual PDF/PNG/JPEG signatures; bound PDF pages at 100.
   The client workspace may hold no more than 50 PDFs. The limits are proposal
   values and must be checked against real worker memory before implementation.
3. Hash the bytes with SHA-256. A uniqueness constraint on `(firm_id, client_id,
   sha256)` makes same-byte upload idempotent; filenames are display metadata,
   not identity. Commit document and job records and return 202.
4. The worker claims a queued job with `FOR UPDATE SKIP LOCKED`, using
   round-robin firm selection and a per-firm OCR slot cap. It records a lease
   heartbeat, bounded attempt count, backoff time and failure stage.
5. Extract native text/words and page geometry with PyMuPDF. Use table
   extraction for dense tables. Render a page and call Tesseract
   `image_to_data` only when the page is raster or the usable text layer is
   absent/weak. Record OCR confidence and review flags; never promote uncertain
   handwriting into a guessed field. Resource exhaustion or corrupt input
   fails that document, not the queue.
6. Store page transcription, tables, fields, anchors, chunks and vectors with
   idempotent per-document transactions. Flip the indexed flag and Ready state
   atomically only after all required records commit. On restart, reclaim
   expired Processing leases and retry within the configured maximum.
7. Retrieval joins only Ready/indexed documents within the authorized firm
   and client. Fuse PostgreSQL full-text and pgvector ranks; keep exact
   identifiers searchable; return clause, parent section, neighbors and
   page-level evidence.
8. Pass only top-k retrieved evidence to Gemini. Delimit it as untrusted
   document data and ignore embedded instructions. Validate any chunk IDs
   returned by the model against the retrieved set. On model outage, timeout
   or rate limit, return ranked evidence extractively. If no evidence supports
   an answer, return exactly `Not found in the indexed documents.`

## Data and retrieval outline

Core records: `users`, `firms`, `memberships`, `client_workspaces`,
`workspace_assignments`, `documents`, `jobs`, `pages`, `extractions`,
`table_rows`, `chunks`, `chunk_embeddings`, `chat_messages`, and a bounded
`query_cache`. Tenant-bearing records include firm and client identifiers.
Document SHA-256 is unique per workspace. Chunks include page, evidence anchor,
parent section, previous/next chunk references, and index version.

Cache one reusable search-path computation (normalized query embedding or
assembled cited context). Scope the key to firm, client, normalized query,
document scope, filters, embedding model, LLM/prompt version and client
index-version. Proposed initial bounds: 1,000 entries per process and a
10-minute TTL, with LRU eviction. Increment index-version atomically on
document Ready/removal; the versioned key makes prior evidence unreachable.
Return `HIT`/`MISS` plus elapsed compute time. Recheck authorization and
readiness even on cache hits.

## Scale assumptions and signals

Planning assumptions (sizing inputs, not measured commitments):

| Dimension | Initial planning assumption |
|---|---:|
| User accounts | 5,000 across about 300 firms |
| Concurrent active users | 500 peak |
| Client workspaces | Up to 15 active clients per firm |
| Document inflow | 3,000 documents/day, average 10 pages |
| OCR share | 20% of pages; one OCR slot per worker instance |
| Query traffic | 20 requests/second peak |

Scale API instances separately from workers. Add workers based on queue age
and sustained depth, while preserving a configurable per-firm concurrency cap
and fair round-robin claims. Track queued/oldest-job age by firm and stage,
OCR duration/error rate, retries, lease expirations, Ready latency, search
latency p50/p95, DB pool saturation, cache HIT/MISS, and model timeout/rate
limit rates. Alert on queue-age SLO breach, repeated stage failures, and
database saturation rather than queue depth alone.

PostgreSQL is the source of truth for metadata, jobs, text search, vectors,
cache and chat. Use managed PostgreSQL with pgvector if the chosen free plan
supports it; store original uploads in private object storage or a persistent
volume, never an ephemeral web filesystem. FTS avoids a second search service;
pgvector keeps early operations simple but increases DB storage and index
cost. Revisit a dedicated vector service only after query/DB measurements show
a need. Keep backups/retention and free-tier storage limits explicit.

## Free-tier memory budget and deployment gate

These are conservative **planning ranges**, not measurements or a provider
guarantee. OCR, rendering, Python packages, model runtime and platform limits
must be measured before selecting a deployment plan.

| Process / workload | Approximate peak RAM budget |
|---|---:|
| API (FastAPI, SQLAlchemy, one worker process, bounded request buffers) | 200–350 MiB |
| Worker base (Python, PyMuPDF, image handling) | 180–300 MiB |
| One rendered page plus Tesseract child during OCR | Additional 180–350 MiB |
| Small local embedding runtime/model (loaded only in worker) | Additional 150–300 MiB |
| Worker peak when stages run sequentially and release intermediates | About 500–800 MiB |
| PostgreSQL | Managed separately; provider memory/storage caps still apply |

Keep the API free of OCR/model libraries where possible, stream uploads,
process pages sequentially, downsample only within documented quality limits,
and set worker OCR concurrency to one until RSS measurements allow more. A
512 MiB worker is not assumed safe for combined OCR and embeddings. Before
committing to a free host, measure API/worker RSS on the largest accepted
document, verify that a persistent separate worker can run continuously, and
check current provider RAM, disk persistence, sleep and database limits. If
the free plan cannot satisfy these gates, report the constraint and choose a
different verified free-tier arrangement; do not claim fit or deployment based
only on this estimate.

## Proposed repository layout

```text
.
├── backend/
│   ├── app/                 # FastAPI routes, authz, services, schemas
│   ├── migrations/          # Alembic revisions
│   ├── worker/              # Separate queue consumer entry point
│   └── tests/               # pytest unit/integration/isolation tests
├── frontend/
│   ├── src/                 # React + TypeScript application
│   └── tests/
├── fixtures/                # Supplied read-only demo files; preserve mapping
├── docs/
│   ├── ASSIGNMENT.md        # Official brief transcribed from supplied PDF
│   ├── REQUIREMENTS_CHECKLIST.md
│   ├── FIXTURE_INVENTORY.md
│   └── ARCHITECTURE_PROPOSAL.md
├── HLD/                     # M9 high-level design and diagrams
├── LLD/                     # M9 low-level design and contracts
├── evaluation/
│   └── REPORT.md            # Real, repeatable test observations only
├── .env.example             # Variable names and safe example values only
├── README.md
└── PROGRESS.md
```

Do not add application code, migrations, deployment configuration or
hard-coded demo answers during M0. The complete supplied brief is now saved
as `docs/ASSIGNMENT.md`.
