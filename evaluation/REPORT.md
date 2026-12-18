> Hosted backend LIVE: https://practice-desk-api-f536.onrender.com
> Latest verification: A3-A6 COMPLETE. Real PostgreSQL full suite: 77 passed, 5 warnings in 949.32s (0:15:49).
> All seven agreed A6 scenario groups PASS. Historical blocked/failed attempts
> below are retained as an audit trail and are superseded by this final run.

# Evaluation Report

All observations below were produced in this workspace. Local Gemini, A1 real
OCR and A2 real-embedding results are recorded below; no live deployment or
hosted PostgreSQL is claimed.

| # | Input | Expected | Observed | Command | Result | Failure notes |
|---|---|---|---|---|---|---|
| 1 | 16 supplied fixture files/README | Fixtures preserve client folders and byte contents | SHA-256 matched all 16 unpacked archive entries | PowerShell archive/hash check | Pass | None |
| 2 | `01_text_invoice.pdf` | Native text and 1 page extraction | 1 page, native-text, extraction JSON | Pytest `test_authorized...` | Pass | None |
| 3 | 24-page Cedar agreement | 24 page transcription records | 24 page records | `test_fixture_pdfs_extract_page_by_page` | Pass | OCR-independent native extraction |
| 4 | 173-row named register PDF | 7 page records/table extraction attempt | 7 pages extracted | `test_fixture_pdfs_extract_page_by_page` | Pass | Actual row accuracy not independently OCR-read in M9 |
| 5 | Three raster fixtures | OCR word confidence and review flags; no guesses | Scanned invoice: 51 words, mean 90.86, 4 flagged; handwritten timber: 413 words, mean 87.90, 40 flagged; rotated timber: 857 words, mean 36.08, 749 flagged | Local API extraction/indexing harness | Pass with review | Rotated image transcription is largely unreadable; visual review required |
| 6 | Corrupted PDF fixture | Failed extraction, no other job blocked | Damaged fixture rejects/fails boundedly in tests | M2/M3/M4 tests | Pass | None |
| 7 | Same PNG bytes, renamed filename | One document, duplicate flag | One document and `duplicate=true` | M2 upload test | Pass | None |
| 8 | Two firms with same bytes | Separate document IDs | IDs differed | M2 cross-firm test | Pass | None |
| 9 | Unassigned accountant | Workspace 403 | 403 | Pytest isolation tests | Pass | None |
| 10 | Cross-firm member | Firm/workspace 404 | 404 | Pytest isolation tests | Pass | None |
| 11 | Repeated query `"  Invoice  "` then `"invoice"` | First MISS, second HIT | First MISS, normalized second HIT | M6 retrieval test | Pass | Local cache is process-local |
| 12 | Document removal after chat | Next scoped query NO_ANSWER, MISS | Removed document absent and exact no-answer | M6 retrieval test | Pass | Cache cleared by removal |
| 13 | Transient failure injection first attempt | Requeue, retry, Ready | First failure requeued; second succeeded | `test_worker.py` | Pass | SQLite claim path, not PostgreSQL lock |
| 14 | Stale Processing lease | Reclaim to Queued | Reclaimed once, lease cleared | `test_worker.py` | Pass | None |
| 15 | Corrupt worker job, max_attempts=1 | Failed extraction stage | Failed and document failed | `test_worker.py` | Pass | None |
| 16 | Cross-firm chat history | 404 for foreign session | 404 foreign, 200 owner | Retrieval test | Pass | None |
| 17 | Original document link | Authorized owner receives PDF; cross-firm receives 404 | PDF response allowed; foreign 404 | M10 retrieval test | Pass | Frontend clickable page viewer not implemented |
| 18 | Six scanned/handwritten fixtures (Juniper timber PDF, Meridian registration scan, Cedar mixed handwritten PDF, scanned invoice PNG, handwritten PNG and rotated JPEG) | OCR transcription with word confidence/boxes, indexing, review flags | All six reached Ready/indexed. Juniper: page means 86.54/90.69, 68 flagged total; Meridian: 92.06, 9 flagged; Cedar page 2: 88.41, 15 flagged; PNG: 90.86, 4 flagged; timber PNG: 87.90, 40 flagged; rotated JPEG: 36.08, 749 flagged | Local API harness; app configuration and Tesseract 5.4.0.20240606 | Pass with review | OCR confidence is not ground truth; rotated handwriting is largely unreadable and left for visual review |
| 19 | Backend/worker local environment loading | Optional project-root `.env`; host environment takes precedence | Shared loader uses `override=False`; safe probe reports key present and model `gemini-3.5-flash-lite` | `test_config.py` + `test_worker.py`; safe config probe | Pass | Secret value intentionally not shown |
| 20 | Gemini model selection | Use a working supported model; never expose key | `gemini-3.8-flash` timed out; `gemini-3.5-flash-lite` returned HTTP 200 and `OK.`; Models endpoint returned HTTP 200 | Live Gemini REST calls | Pass with model change | Timeout has no HTTP response; model availability does not guarantee request latency |
| 21 | Juniper/Meridian scan questions | Ready indexed evidence only; citations validated; no unsupported GSTIN inference | A1 local extractive chat returned supplier/manufacturer evidence with validated citations. Juniper and Meridian GSTIN OCR candidates were below 70 and not accepted as facts. Gemini was disabled for A1 | Temporary local API/SQLite harness | Pass with review | This is local extractive output, not a live Gemini answer; GSTINs require visual review |
| 22 | Gemini failure paths | Provider failure returns cited extractive fallback | Invalid key: provider HTTP 400 and local chat HTTP 200 with `fallback=true`; simulated timeout also returned cited fallback | Live invalid-key request; simulated-timeout chat | Pass | Real key/settings restored and safe config rechecked |
| 23 | Secret/log safety | No key or document text in reports/logs/test output | Whole-repository scan printed only `.env:14`; `.env.example`, `.dockerignore`, and `render.yaml` were clean; captured test output had no key or fixture text | Values-suppressed scanner and captured full pytest output | Pass | `.env:14` is the intentionally configured local secret; its value was never emitted |
| 24 | Full backend regression suite | All tests pass after A1 | `52 passed, 2 warnings in 28.53s` | `python -m pytest -q` | Pass | Existing Starlette/httpx and HTTP 422 alias deprecation warnings |
| 25 | A2 real embeddings and retrieval | Real local embeddings, model-aware cache/index, fixture re-index and retrieval of buried clause, no-answer and exact GSTIN | FastEmbed MiniLM-L6-v2; 14 documents / 83 chunks indexed; all three retrieval checks passed with validated citations | Local FastEmbed runtime + temporary SQLite/API harness; full pytest | Pass | Local memory/latency measurements are not a deployed-container certification |
| 26 | Single-process memory and provider fallback | Share one local model across API/worker; keep lexical retrieval available when provider is unavailable | Separate process working sets: API 256.9 MB, worker 255.8 MB; in-process API/worker 264.4 MB. Keyword-only fallback and provider selection tests pass | Local Windows process measurement; backend/frontend tests; `docker compose config` | Pass with limits | Docker daemon unavailable for image build; hosted Gemini embedding was mocked, not called live |
| 27 | A3 real PostgreSQL and A2 hosted embedding check | Migrations/API/worker/full suite and queue semantics on PostgreSQL; one live Gemini embedding request | Docker unavailable; configured PostgreSQL connection failed DNS resolution. Live Gemini embedding succeeded with model `gemini-embedding-2`, 768 dimensions. SQLite-backed full suite: `62 passed, 1 warning in 47.50s` | Docker availability probe; sanitized SQLAlchemy connection probe; real Gemini embed call; `python -m pytest -q` | BLOCKED / partial | PostgreSQL verification cannot start until a reachable Neon URL is configured; Docker daemon unavailable |

## Full observed commands

```powershell
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q } finally { Pop-Location }
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q 'tests\test_extraction.py' } finally { Pop-Location }
& '.\.venv\Scripts\python.exe' -m compileall -q 'backend\app' 'backend\tests' 'backend\migrations'
Push-Location 'frontend'
npm run build
Pop-Location
docker compose config
```

Observed:

- These commands and outcomes are historical M10/A1 snapshots; the latest A2
  full-suite result is recorded in row 25 and the A2 section below.
- Earlier backend baseline: `45 passed, 2 warnings`.
- Full backend pytest after Gemini changes: `51 passed, 2 warnings in 10.03s`.
- Targeted extraction pytest: `18 passed, 1 warning in 4.15s`; because
  Tesseract is not installed, this verifies only the explicit OCR-unavailable
  fallback and review flags.
- Python compileall: succeeded.
- Frontend build: succeeded.
- `docker compose config`: succeeded.

## Historical M10 OCR installation attempt (superseded by A1)

- Tesseract 5.4.0 installer SHA-256 matched the winget manifest:
  `c885fff6998e0608ba4bb8ab51436e1c6775c2bafc2559a19b423e18678b60c9`.
- Chocolatey reported `There is not enough space on the disk.` (C: had
  0.11 GB free); winget with user scope reported `No applicable installer found`.
- The verified installer could not be launched without elevation:
  `The requested operation requires elevation. (0x800702E4)`.
- Therefore no scan/handwriting OCR was executed and no accuracy score is
  claimed. The scanned/handwritten fixture evaluation remains blocked.

## Gemini live verification

### Safe configuration and model discovery

- `python-dotenv` is declared in backend requirements. Backend and worker use
  the shared config loader, which reads optional `F:\practice-desk\.env` with
  process environment variables taking precedence.
- Safe config output (no key value):

  ```text
  key present: true
  model: gemini-3.5-flash-lite
  ```

- The live `generateContent` model-list endpoint returned HTTP 200. It listed
  these model names as supporting `generateContent`:

  ```text
  antigravity-preview-05-2026
  antigravity-preview-09-2026
  antigravity-preview-latest
  gemini-2.5-computer-use-preview-10-2025
  gemini-2.5-flash
  gemini-2.5-flash-image
  gemini-2.5-flash-lite
  gemini-2.5-flash-preview-tts
  gemini-2.5-pro
  gemini-2.5-pro-preview-tts
  gemini-3-flash-preview
  gemini-3-pro-image
  gemini-3-pro-image-preview
  gemini-3.1-flash-image
  gemini-3.1-flash-image-preview
  gemini-3.1-flash-lite
  gemini-3.1-flash-lite-image
  gemini-3.1-flash-lite-preview
  gemini-3.1-flash-tts-preview
  gemini-3.1-pro-preview
  gemini-3.1-pro-preview-customtools
  gemini-3.5-flash
  gemini-3.5-flash-lite
  gemini-3.5-transcribe
  gemini-3.6-flash
  gemini-3.7-flash
  gemini-3.8-flash
  gemini-3.8-flash-lite-tts
  gemini-3.8-flash-tts
  gemini-4-argon
  gemini-4-carbon
  gemini-4-hydrogen
  gemini-4-neon
  gemini-flash-latest
  gemini-flash-lite-latest
  gemini-nano-banana-2.1
  gemini-nano-banana-3
  gemini-omni-1.1-flash
  gemini-omni-1.2-flash
  gemini-omni-flash-preview
  gemini-pro-latest
  gemini-robotics-er-2-preview
  gemini-transcribe-1
  gemma-4-26b-a4b-it
  gemma-4-31b-it
  lyria-3-clip-preview
  lyria-3-pro-preview
  lyria-3.5
  lyria-4
  nano-banana-pro-preview
  ```

### Real generation and indexed fixture chat

- A live `gemini-3.8-flash` generation request timed out without an HTTP
  response. The model was listed as supported, but did not respond within the
  request timeout.
- A live `gemini-3.5-flash-lite` request to `Reply with the word OK` returned
  HTTP 200 and the response `OK.`. This was selected as the working default in
  code, `.env.example`, README and docs. The local `.env` model setting was
  changed only because it held the previous model.
- Four text-bearing Juniper/Meridian fixture documents were uploaded, processed
  and confirmed Ready/indexed in a temporary local API/worker harness. Four
  real Gemini chat requests returned HTTP 200. For each, the server validated
  returned chunk IDs against the retrieved evidence; prompts contained only
  top-k retrieved chunks, and chunk counts/sizes were logged rather than
  document text.
- The Meridian response separately treated bill-to party, seller, manufacturer
  and GST registrant; unsupported GSTIN information was not inferred. The
  Juniper timber question was answered as not established. At that earlier
  Gemini run, the timber and registration scans were not included because OCR
  was unavailable; A1 later processed them locally with Gemini disabled.

### Failure fallback, tests and safety

- With a temporary invalid key, Gemini returned HTTP 400; the local chat API
  returned HTTP 200 with extractive mode, `fallback=true`, and a cited ranked
  passage. A simulated timeout produced the same cited extractive fallback.
  Real settings were restored; the final safe probe reported key present and
  model `gemini-3.5-flash-lite`.
- Full pytest command: `python -m pytest -q`. Observed: **51 passed, 2
  warnings in 10.03s**. Captured test output was checked and contained neither
  the configured key nor fixture document text.
- Whole-repository secret-pattern scan emitted only `.env:14` (path and line
  number only). `.env.example`, `.dockerignore` and `render.yaml` had no
  secret-like findings; `.env` is covered by `.gitignore`. No key value was
  printed, logged, or written to this report.

## Migration verification

Temporary SQLite upgrade/check/downgrade/re-upgrade cycles were run for M3,
M4 and M5 heads. Last M8 cycle reported `No new upgrade operations detected`
and successful upgrade/downgrade/re-upgrade.

## Limitation and next improvement

Remaining OCR work includes orientation handling and improved review of
low-confidence handwriting. Other gaps are PostgreSQL `SKIP LOCKED` plus
hosted storage, clickable PDF/image citation links and a live deployed demo.
A2's local FastEmbed measurements do not certify memory use in a deployed
container or multiple-process setup.

## A1 — observed OCR, indexing and questions

### Tesseract and extraction

- The application loaded its configured `TESSERACT_CMD` from the project
  `.env`; the version-only probe printed `5.4.0.20240606`.
- A temporary local API harness uploaded, extracted and indexed six fixtures
  to Ready status using temporary SQLite/storage. The Gemini call function was
  disabled, so fixture text remained local.
- Extracted snippets and measured word-level confidence:
  - Juniper timber scan p.1: “Legal name: Cedarline Timber Company … GSTIN
    sample: 05DEMOX0205T1ZX”; 403 OCR words, mean 86.54; 50 words flagged
    below 70.
  - Juniper timber scan p.2: “Legal name: Cedarline Timber Company … GSTIN
    sample: 0SDEMOX0205T1ZX”; 307 OCR words, mean 90.69; 18 flagged.
  - Meridian registration p.1: “Legal name: Arcbeam Rolling Works … GSTIN
    sample: OSDEMOXO105A1ZX”; 205 OCR words, mean 92.06; 9 flagged.
  - Cedar mixed packet p.1 used native text; p.2 OCR: “Receiving desk: manual
    record … Hand-filled after unloading”; 160 OCR words, mean 88.41; 15
    flagged.
  - Scanned invoice PNG: “Date: 04 Dec 2026 | Currency: INR … Quartz Paper
    Co.”; 51 words, mean 90.86; 4 flagged.
  - Handwritten timber PNG: same printed supplier area as the Juniper scan;
    413 words, mean 87.90; 40 flagged.
  - Rotated handwritten timber JPEG: OCR snippet began “Bi � Fe S Fa …”;
    857 words, mean 36.08; 749 flagged. This is not a usable transcription;
    visual review is required.
- Ambiguous-region flags are word-level boxes in normalized image coordinates.
  Examples: Juniper p.1 `05DEMOX0205T1ZX` at confidence 61 and p.2
  `0SDEMOX0205T1ZX` at 47; Meridian `OSDEMOXO105A1ZX` at 50. These strings
  are OCR candidates only and are not reported as verified GSTINs. Unreadable
  handwriting remains flagged; no correction or guess was made.

### Indexed questions and citation validation

Both questions used the local extractive fallback (`fallback=true`), with
Gemini disabled:

- **Juniper — “Who is the timber supplier and what is the GSTIN?”** The
  returned evidence names **Cedarline Timber Company** as the supplier. GSTIN
  remains unresolved because the OCR candidates above are low confidence.
  Returned citations, each validated as Ready, indexed, and in the requested
  document scope:
  - Page 1: `89a47161-2e08-44d7-b03a-81f1577a3ff8`
  - Page 2: `3ca9ae20-8a90-4402-8da8-1b57363ffad3`
  - Page 1: `d4bd32f4-a536-4554-9f8a-86cd60c77088`
- **Meridian — “Who is the manufacturer and what is the GSTIN?”** The
  returned evidence names **Arcbeam Rolling Works**. GSTIN remains unresolved
  because the OCR candidate is confidence 50. The returned citation was
  validated Ready, indexed and in document scope:
  - Page 1: `020a5e26-857f-4c1c-9f2a-03c4132d31e9`

### A1 parser fix and final tests

The rotated JPEG exposed a parser crash when a currency-symbol regex match had
no capture group. `_first_match` now returns the full match when there is no
capture group; a focused regression test was added. The raster fixture test
now accepts real word-level OCR with ambiguity flags or the existing explicit
OCR-unavailable review warning.

Full backend pytest command: `python -m pytest -q`. Observed:
**52 passed, 2 warnings in 28.53s**. Warnings are existing Starlette/httpx
test-client and HTTP 422 alias deprecations.

## A2 — real embeddings, re-index and retrieval checks

### Model and resource measurements

- Replaced the SHA-256 hash-vector prototype with FastEmbed CPU/ONNX
  `sentence-transformers/all-MiniLM-L6-v2`, configured through
  `EMBEDDING_MODEL`. The model emits normalized 384-dimensional vectors;
  verified L2 norm was `1.0`. FastEmbed lists the model at approximately
  90 MB and Apache-2.0 licensed:
  <https://qdrant.github.io/fastembed/examples/Supported_Models/>.
- Cold model initialization/download took **28.212 s** on this machine. Warm
  embedding latency was **8.16 ms p50 / 9.03 ms p95** over 30 calls.
- Local standalone process RSS: **85.2 MB** before load, **207.9 MB** after
  model load, and **209.3 MB** after queries. This is roughly 123 MB
  additional resident memory for the loaded model and inference runtime. It
  is below 512 MB in this standalone measurement; whether that is enough
  headroom depends on the deployed application's baseline and tier. This is
  not a deployed-container peak-memory certification. API and worker
  processes each hold their own model instance and must be budgeted separately.
- Re-indexed **14 usable fixture documents / 83 chunks** with the real model;
  every document was Ready and every vector carried the configured model ID.
  Re-indexing took **27.86 s** in the successful local run. The model is
  lazily loaded, and concurrent cold initialization is serialized per process.

### Retrieval checks with real model and fixture data

Gemini was disabled; the fixtures stayed local. Each returned citation was
checked against the Ready/indexed fixture records:

- **Buried clause in the Cedar 24-page agreement — PASS.** Retrieved the
  remedy deadline “14 calendar days” on page 13. Validated citation chunks:
  - Page 13: `f6519376-393f-4763-a468-1fe482ff57fa`
  - Page 12: `13f50d1a-df57-4eb2-8b20-7b05eac560ca`
  - Page 11: `c461b2a7-8565-441d-83c0-361039f7dc18`
- **No-answer query — PASS.** Asked “Who won the 2032 Nobel Prize for
  quantum biology?”; exact response was `Not found in the indexed documents.`
  with zero citations.
- **Exact GSTIN lookup — PASS.** Query for `05DEMOX0441J1ZX` returned that
  exact value from the Juniper steel invoice. Validated citation chunks:
  page 2 `b653235a-7326-4d09-acfd-e90f4621fe2e` and page 1
  `493184d0-4845-4a3e-8bd1-c417ca415a75`.

The query-cache key includes the embedding model; a focused test verifies that
changing the model changes the key. Persisted vectors also store the model ID,
and mismatched model vectors are excluded from cosine scoring. Extraction
re-indexes chunks when their stored model ID is stale or missing.

### A2 verification

- Full backend command: `python -m pytest -q`
- Focused retrieval tests: **14 passed in 4.00s**.
- Observed: **55 passed, 1 warning in 29.60s**. The warning is the existing
  Starlette HTTP 422 alias deprecation.
- `pip check`: `No broken requirements found.`
- Pylance syntax checks: no syntax errors in the modified retrieval module
  or retrieval tests.

## Deployment memory and provider follow-up

- `WORKER_IN_API_PROCESS=true` starts the queue worker in a managed API
  lifespan thread. The FastEmbed model is still lazy-loaded and the API/worker
  use the same per-process model cache. Compose and Render select this mode;
  Compose's separately deployed worker is behind the `separate-worker` profile.
- Windows working-set measurements after actual local embedding calls:
  - API module plus query embedding: **256.9 MB** (baseline after imports:
    114.8 MB).
  - Worker module plus document embedding: **255.8 MB** (baseline after
    imports: 114.0 MB).
  - API `TestClient` with the in-process worker thread running, after query and
    document embedding: **264.4 MB**. The app used a temporary SQLite database.
  - Separate-process RSS values sum to **512.7 MB**. This is a local working
    set comparison, not container peak memory or a hosted-tier guarantee.
- Both backend Dockerfiles download `sentence-transformers/all-MiniLM-L6-v2`
  into `/opt/fastembed` during image build; the image sets the same model ID
  and cache path for runtime use. `docker compose config` passed for default
  and separate-worker profiles. `docker info` failed because the
  `dockerDesktopLinuxEngine` endpoint was unavailable, so no image build or
  startup-with-baked-model test could be run.
- `EMBEDDING_PROVIDER` accepts `local` or `gemini`. The hosted implementation
  uses `gemini-embedding-2`, query/document prefixes, and 768 output
  dimensions. REST request shape and provider-unavailable cases are unit
  tested with a mock; no live Gemini embedding request was made.
- If an embedding provider is unavailable during indexing, indexed chunks
  persist without vectors; chat uses lexical scores only and returns
  `retrieval_mode=keyword_only`, displayed in the UI as
  “Keyword-only fallback (embeddings unavailable)”.
- Targeted backend tests: **30 passed in 5.06s**. Full backend pytest:
  **62 passed, 1 warning in 33.19s**. The warning is the existing Starlette
  HTTP 422 alias deprecation. Frontend `npm run build` succeeded and
  `pip check` reported no broken requirements.

## A3 — PostgreSQL verification attempt (blocked)

- `docker info --format '{{.ServerVersion}}'` failed because the
  `dockerDesktopLinuxEngine` endpoint was unavailable.
- A sanitized SQLAlchemy probe found `DATABASE_URL` configured in `.env`, but
  connecting failed with `OperationalError` at DNS resolution of the configured
  host. After the user confirmed updating `.env`, a direct `.env`-only probe
  still returned `DOTENV_FILE_DNS=UNRESOLVED`; no process-environment override
  was present. The DSN, hostname and all credentials were suppressed.
- No migration or API/worker process was run on PostgreSQL. PostgreSQL queue
  locking (`FOR UPDATE SKIP LOCKED`), retry limits, stale-job recovery,
  per-firm fairness, atomic `index_version`, idempotent re-processing, and
  SQLite/PostgreSQL behavioral differences are **UNVERIFIED**. The full suite
  uses the SQLite fixture in `backend/tests/conftest.py`; its result must not
  be interpreted as PostgreSQL coverage. The app does not use pgvector.
- A2 follow-up real hosted embedding request succeeded. Observed:
  `PROVIDER_REQUEST=gemini`, `GEMINI_EMBEDDING=OK`,
  `MODEL=gemini-embedding-2`, `DIMENSIONS=768`, `VECTOR_PRESENT=True`.
  The key was not printed. The image-baked model remains unverified until
  Docker can build the image.
- Full backend suite after the A3 attempt: **62 passed, 1 warning in 47.50s**,
  using the existing SQLite fixture. The warning is the Starlette HTTP 422
  alias deprecation.
- `git check-ignore .env` confirmed the local environment file is ignored.
## Resumed A3-A6 verification — 2026-12-18

**A3: BLOCKED.** Actual connection confirmation: `false`.
The saved application-root `.env` still specifies a non-PostgreSQL database;
the sanitized diagnostic was `DIAGNOSTIC=NOT_POSTGRESQL`. Credentials and raw
connection exceptions were not printed. The connection probe was configured
with pool_size=1, max_overflow=0 and connect_timeout=10.

Full existing backend suite command: `python -m pytest -q --tb=no`.
Actual result: **12 failed, 50 passed, 3 warnings in 39.17s** (exit code 1).
These are SQLite-fixture results, not PostgreSQL coverage. Failures remain
unresolved. Raw captured output was suppressed to protect secrets.

PostgreSQL migrations, API/worker execution, SKIP LOCKED, retries, stale-job
reclaim, per-firm fairness, atomic index_version changes, idempotent processing,
and SQLite/PostgreSQL differences: **UNVERIFIED**. No PostgreSQL runtime or
application-pool change was made. A4, A5 and all seven A6 scenarios are
**UNVERIFIED / NOT STARTED** in this run because execution stopped at A3's blocker.

Required next step: save the Session pooler URL in the `.env` actually read
by the app (`D:\practice-desk\practice-desk\.env`). Do not paste credentials
into chat. Historical results below belong to earlier runs and do not
supersede this failed verification attempt.



## A3 Supabase verification in progress — 2026-12-18

Connection confirmation: `true`. Migrations: `MIGRATIONS=PASS`.
The saved URL is read privately; PostgreSQL URLs are normalized to the installed
psycopg driver. Application engines use pool_size=3, max_overflow=0; tests
use a generated isolated schema, never truncate application tables.

Focused real PostgreSQL result: **7 passed, 2 warnings in 77.63s**.
Observed outputs: SKIP_LOCKED=PASS; PER_FIRM_CONCURRENT_CAP=PASS;
PER_FIRM_FAIRNESS=PASS; STALE_OWNER_FENCE=PASS; ATOMIC_INDEX_FLIP=PASS;
IDEMPOTENT_REPROCESS=PASS; CONCURRENT_INDEX_INCREMENTS=PASS (advance by 2);
POSTGRES_API_WORKER=PASS (upload=202, background status=Ready, health=200).

Fixes: lock each firm while checking queue slots; LIMIT 1 SKIP LOCKED claims;
reclaim only unlocked expired jobs and respect attempt limits; reject stale
lease owners; repeated successful jobs are no-ops; increment index_version
with SQL arithmetic in the same commit as indexed chunks and Ready status.
SQLite has no equivalent row-lock semantics; concurrent queue guarantees are
verified on PostgreSQL only. PostgreSQL timezone-aware timestamps are handled
alongside SQLite naive UTC timestamps.

SQLite comparison: **62 passed, 6 PostgreSQL-only skipped, 3 warnings in 40.94s**
(before adding the seventh PostgreSQL test). Earlier 12 upload failures were
filesystem sandbox restrictions; the comparison passed with temporary-file access.
The full PostgreSQL run remains in progress. One initial run was interrupted
when it appeared stalled; an isolated authorization check passed in 19.47s.
Per-test progress in the replacement run confirms forward progress.


### A3 completed — verified PostgreSQL results

Full command: `python verify.py postgres` (pytest -v -rP --tb=short).
Actual result: **69 passed, 3 warnings in 379.97s (0:06:19)**.
All seven PostgreSQL concurrency/API-worker checks and the existing retry,
stale recovery, authorization, extraction, retrieval and cache tests passed.
Warnings are dependency deprecations (OpenTelemetry, Starlette/httpx, HTTP 422).
The original upload failures do not reproduce outside the file-access sandbox.
The local backend was restarted with Supabase on port 8001; observed
`LIVE_API_HEALTH=200`, `LIVE_FRONTEND=200`, `SUPABASE_DEMO_SEED=PASS`.
SQLite and PostgreSQL both pass applicable tests; only PostgreSQL supplies
row-level SKIP LOCKED and concurrent queue/index guarantees.
No DSN, password or API key was printed. A3 complete; proceeding to A4.


## A4 completed — original citation viewer

Added authenticated citation metadata and original-page PNG routes, native-text
and OCR word-coordinate highlights, an accessible dialog, and authenticated
original-file downloads. Tokens are sent only in Authorization headers.
The viewer closes when switching firm/client or logging out. Deleted or stale
chunks return 404; unavailable highlights are explicitly labeled.

Real PostgreSQL full pytest: **71 passed, 3 warnings in 454.89s (0:07:34)**.
Observed native-PDF output: page=1, highlights=63. OCR PNG: page=1, highlights=48.
Unauthenticated/cross-firm/unassigned/wrong-client requests returned 401/403/404;
a deleted citation returned 404. Backend fixture tests used actual Tesseract.

Real Edge browser output: **CITATION_BROWSER=PASS; highlights=63;
original_download=PASS; mobile=PASS; escape=PASS**. Screenshots are in
`evaluation/runs/a4-citation-desktop.png` and `a4-citation-mobile.png`.
Frontend production build passed.

A preliminary browser run submitted before client loading finished; the harness
now waits for the document. Another live Gemini response returned no answer and
no citations despite the fixture being ready. Provider answer quality is not
claimed as verified by the viewer check. The repeatable browser run uses a
separate local server with extractive answers and real PostgreSQL; saved Gemini
settings were not changed. A4 complete; proceeding to A5.


## A5 completed — member management and PostgreSQL verification

Implemented member listing, private invitation codes and acceptance, invitation
revocation, role changes, removals and per-client assignments. Owners/self
memberships are protected; admins cannot promote or manage admins. Clients
are restricted to one workspace. Removing membership immediately denies
requests with an existing session. Supabase app tables have RLS enabled with
no anonymous policy; a real anon-role SELECT check returned zero app rows.

Full PostgreSQL command: `python verify.py postgres` (from backend).
Actual summary: **75 passed, 4 warnings in 516.32s (0:08:36)**. This run collected the 75 A1-A5 tests before
the A6 scenario harness was added. No failures or skipped PostgreSQL checks.
Observed outputs: MEMBER_ROLES=PASS; MEMBER_TENANT_SCOPE=PASS;
INVITATION_REVOKE=PASS; SUPABASE_RLS=PASS.
Frontend build passed. Two-session Edge browser output:
`MEMBER_BROWSER=PASS; invitation_signup=PASS; assignment=PASS; role_change=PASS;
privileged_controls_hidden=PASS; removed_session=404`.
Desktop/mobile screenshots: `evaluation/runs/a5-members-desktop.png` and
`a5-members-mobile.png`; the mobile harness also checks page overflow.
Full redacted transcript: `evaluation/runs/a5-postgres.txt`.
A5 complete; proceeding to the seven user-approved A6 groups.


## A6 — real-fixture scenario results and connection blocker

The seven groups below were explicitly approved by the user. The initial
PostgreSQL fixture harness used actual Tesseract, actual all-MiniLM-L6-v2
384-dimensional embeddings, and extractive answers with Gemini disabled in
the test process. No saved provider settings were changed. Fixtures stayed
local; PostgreSQL held extracted data in a disposable test schema.

Initial focused pytest: **1 failed, 4 warnings in 245.92s (0:04:05)**.
One test executes all seven groups and records each outcome independently.
Observed initial results (preserved in `evaluation/runs/a6-initial-scenarios.json`):

| Group | Initial real PostgreSQL result | Actual output / expectation | Latest status |
|---|---|---|---|
| 1. Extraction/OCR | FAIL | Expected structured rows and reported total; baseline PDF returned zero rows and no parsed total. Scanned image returned zero rows. | Fixed locally; PostgreSQL rerun UNVERIFIED |
| 2. Buried clause/no-answer | FAIL | Exact phrase assertion did not account for PDF line breaks. | Matching fixed locally; PostgreSQL rerun UNVERIFIED |
| 3. Upload/dedup/bad file | PASS | New document Queued while ready evidence was queried; new document later returned 2 citations; duplicate document count=1; bad-file HTTP=422. | PASS from initial run |
| 4. Retry/recovery/fairness | PASS | First injected attempt returned Queued; recovered on attempt=2; stale reclaim=1; extraction records=1. Fairness and concurrent firm caps passed in A5's full PostgreSQL suite. | PASS from initial run |
| 5. Cache invalidation | PASS | MISS -> HIT -> MISS after indexing -> MISS after deletion. | PASS from initial run |
| 6. Tenant isolation/steel evidence | PASS | Juniper evidence names Northforge Steelworks; Meridian supplier evidence names Rivetlane Metals Distribution. Unassigned HTTP=403; foreign firm=404; ready evidence remained queryable while the other firm's document was Processing. | PASS from initial run |
| 7. Citation/member access | PASS | 63 highlight boxes; original page HTTP=200; before assignment=403; after assignment=200; after removal=404 with existing session. | PASS from initial run |

The steel outputs are scoped extractive passages, not a certified synthesized
manufacturer/GST registration answer. Full initial answer text and observed
outputs are in the JSON artifact. Handwritten character accuracy and
independent 173-row-register reconciliation remain UNVERIFIED.

### Corrections and subsequent local verification

- Added invoice table recovery from aligned word coordinates for borderless
  PDFs and OCR images. Rows require an observed header and numeric quantity/
  amount; no missing values are guessed. Existing extraction tests still pass.
- Recognize currency codes between total labels and amounts.
- Real baseline invoice now returns 3 rows, reported_total=11890.00 and
  computed_sum=11590.00. The separate handling charge is preserved; the
  mismatch flag is not silently reconciled. A regression test checks the
  three actual row descriptions and amounts.
- Real scanned invoice now returns 3 rows, reported_total=3250.00 and
  computed_sum=3240.00. OCR values remain reviewable rather than certified.
- Normalize whitespace in the clause assertion. An independent real-model
  local retrieval probe returned LOCAL_CLAUSE_RETRIEVAL=True and top source
  pages [13, 1, 11, 9, 24]. The expected clause is on page 13: a remedy
  request must be received within 14 calendar days after scheduled delivery.
- Focused extraction pytest: **20 passed, 2 warnings in 25.61s**.
- Latest full local pytest (`python verify.py sqlite`):
  **68 passed, 9 skipped, 3 warnings in 47.35s**. The skips are 7 PostgreSQL
  concurrency checks, Supabase anon-role RLS, and the A6 PostgreSQL harness.
  This is not a replacement for real PostgreSQL verification.

### Blocker and reproduction

The final full PostgreSQL run could not start: `VALIDATION_ERROR=OperationalError`.
A sanitized follow-up reported POSTGRES_ERROR=DNS. A later direct retry read
the current .env privately and reported POOLER_DNS=UNRESOLVED,
PUBLIC_DNS=RESOLVED, POSTGRES_CONNECTION=False. No hostname, connection
string, database password or key is included in these diagnostics.

A3/A4/A5 historical PostgreSQL passes remain valid for those earlier revisions.
The latest extraction changes and corrected A6 assertions have not completed
a full PostgreSQL run: **UNVERIFIED**. Do not report all seven scenarios as
passing. One initial broad A6 run was deliberately interrupted to isolate
the scenario harness; it supplies no passing full-suite result.

Resume after confirming the Supabase project is active and saving its current
Connect -> Session pooler URI in the application-root .env. Keep credentials
private. Then, from backend, run:

```powershell
& '..\.venv-local\Scripts\python.exe' verify.py postgres
```

The runner creates a generated isolated schema, applies migrations, runs every
test and removes that schema. Current full collection is 77 tests. Confirm
all seven scenario outcomes in `evaluation/runs/a6-scenarios.json` and preserve
the final full transcript before changing A6's status to complete.


## A6 completed — final resumed PostgreSQL verification

Connection confirmation: true. Full pytest result: **77 passed, 5 warnings in 949.32s (0:15:49)**.
All 77 tests passed, with no failures or skips. Warnings are dependency/API
deprecations. The run used real Supabase PostgreSQL in a migrated disposable
schema, actual Tesseract and the local 384-dimensional embedding model.

| Agreed scenario | Final result | Real output |
|---|---|---|
| Extraction/OCR | PASS | Text invoice: 3 rows, total 11890.00. Scan: 3 rows, total 3250.00, 50 OCR words. Timber: 61 review words. |
| Buried clause/no-answer | PASS | Source page 13, 14 calendar days; unsupported query returned exactly `Not found in the indexed documents.` |
| Upload/dedup/bad file | PASS | Queued upload alongside ready-document query; 2 citations after processing; duplicate count 1; damaged PDF HTTP 422. |
| Retry/recovery/fairness | PASS | First injected failure Queued, recovered attempt 2; 1 stale reclaim; 1 extraction row. Full-suite fairness/concurrent slot checks also passed. |
| Cache invalidation | PASS | MISS -> HIT -> MISS after indexing -> MISS after deletion. |
| Tenant isolation/steel evidence | PASS | Distinct scoped supplier passages; unassigned 403, foreign firm 404; ready documents queried while foreign upload Processing. |
| Citation/member access | PASS | 63 highlights; original page 200; before assignment 403, after assignment 200, after removal 404. |

The resumed pooler connection ignored the startup search_path option. One
initial attempt hit a setup error and a table-reset lock wait in public; it
was stopped and provides no passing result. The runner now explicitly SETs
and verifies its test schema on connection. Fixtures assert current_schema
before migrations and qualify every TRUNCATE target with the generated test
schema. A separate pooler probe reported POOLER_SCHEMA_ISOLATION=True.
The final full run passed these guards and cleaned up its disposable schema.

Reproduction from backend: `python verify.py postgres`. This final run placed
`tests/test_demo_scenarios.py` first, followed by every other test module;
all 77 tests were collected. Full redacted transcript:
`evaluation/runs/a6-postgres.txt`. Machine-readable outputs:
`evaluation/runs/a6-scenarios.json`. Earlier failed outputs are preserved in
`evaluation/runs/a6-initial-scenarios.json`. Both earlier failures are resolved.

A5 remains complete with its original 75-pass PostgreSQL and browser results;
this final run also reverified all member-management checks.
Remaining limitations: handwritten character accuracy and independent
173-row register reconciliation are UNVERIFIED. Live Gemini answer quality
and Docker deployment are not established by this extractive-answer run.


## GitHub publication and local Docker verification

Repository: https://github.com/Srishti-001/practice-desk (main). Initial
reviewed commit pushed successfully: 1e84ba7. The staged-file scan found no
configured secret values; .env, local data and dependency environments are
ignored. Git attributes preserve all binary fixtures byte-for-byte.

Local backend Docker build and startup passed. URL: http://127.0.0.1:8003;
API docs: /docs. Docker health=healthy. Actual verification output:
health_http=200; upload_http=202; worker_status=Ready; ocr_method=ocr;
ocr_words=49; invoice_rows=3; original_bytes_preserved=true;
unauthenticated_http=401; deduplication=PASS.
The image's model produced 384-dimensional vectors with networking disabled;
runtime UID=10001; /app/.env absent. One observed container memory sample was
255.6 MiB; this is not a peak-memory guarantee for Render's free tier.
The source verification artifact is evaluation/runs/docker-local.json.

The local frontend now points privately to port 8003. Local uploads use a
Docker named volume. Container dependencies resolved under Linux/Python 3.12;
the 77-pass PostgreSQL suite was the earlier Windows/Python 3.10 run. The
container was verified through real API/OCR/worker probes, not a second full
Linux pytest suite.

Render's backend-only free-plan Blueprint is prepared in render.yaml with
health check /health. Actual Render deployment is UNVERIFIED and pending
account connection. No paid resources are authorized. On the chosen free
plan uploads are temporary; existing Windows/local-Docker originals are
not copied to Render. Re-upload demo fixtures on the hosted service.


## Render service created — private environment configuration pending

Created a single free Docker web service in the user-confirmed My Workspace:
https://practice-desk-api-f536.onrender.com
Dashboard environment page:
https://dashboard.render.com/web/srv-dcii586gekts73f4la4g/env
Service ID: srv-dcii586gekts73f4la4g. Region: Singapore.
Repository: Srishti-001/practice-desk, branch main, source commit 7ea495a.
Docker context ./backend, Dockerfile ./backend/Dockerfile, health path /health,
plan free. No paid resources, extra database or separate worker were created.
The service was created directly through Render's integration; render.yaml
is a matching reference, not an adopted/managed live Blueprint.

Creation and image build were observed, but deployment health and real hosted
API/worker probes remain UNVERIFIED pending DATABASE_URL and
PRACTICE_DESK_SECRET_KEY being set privately in Render's Environment page.
The user was asked to copy the corresponding private local values there and
choose Save, rebuild, and deploy. No secret values were sent in chat or placed
in the service-creation arguments. Once saved, inspect the new deploy ID, wait
for live status and run the hosted upload/OCR/citation checks.
The prior local Docker verification and 77-pass PostgreSQL suite remain valid.
Free-plan uploaded originals remain temporary and local files were not moved
to the cloud service.


## Render deployment LIVE — verified hosted backend

Public API: https://practice-desk-api-f536.onrender.com
API docs: https://practice-desk-api-f536.onrender.com/docs
Workspace: user-confirmed My Workspace. Free Docker web service in Singapore.
Service: srv-dcii586gekts73f4la4g. Deploy: dep-dcii6oqfngtc73e1nkrg,
status live, source commit 7ea495a. The first deploy failed before the
private environment settings were supplied. After the user saved them
privately in Render, the subsequent deployment became live.

Real hosted fixture output: health_http=200; upload_http=202;
worker_status=Ready; ocr_method=ocr; ocr_words=49; invoice_rows=3;
original_bytes_preserved=true; unauthenticated_http=401; deduplication=PASS;
chat_http=200; retrieval_mode=hybrid; answer_mode=extractive;
highlight_boxes=48; citation_page_http=200. This exercised the real Supabase
database, hosted queue worker, baked model, Tesseract and source-page viewer.
Artifact: evaluation/runs/render-live.json. Reproduce from backend:
`python verify_container.py https://practice-desk-api-f536.onrender.com`.
The verifier creates a synthetic account and fixture workspace per run.
The earlier full suite remains **77 passed, 5 warnings in 949.32s**; these
are additional hosted probes, not a second full cloud pytest run.

The local frontend now targets Render in its ignored environment file. The
local Docker container was stopped after cloud startup because both workers
share one queue but have separate uploaded files. Use separate development
databases or shared object storage before running both workers together.

On the chosen free plan, originals are temporary and may disappear on
restart/redeploy/spin-down, while database rows remain. Local originals were
not copied to Render; re-upload demo fixtures to the hosted service.
Handwritten accuracy, independent 173-row reconciliation and live Gemini
answer quality remain UNVERIFIED. The service is direct-created through
Render's integration; render.yaml is a matching reference, not a live adopted
Blueprint. Documentation-only commits use [skip render] to preserve the
verified deploy and its temporary uploads.
