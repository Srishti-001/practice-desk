> Hosted backend LIVE: https://practice-desk-api-f536.onrender.com
> Latest verification: A3-A6 COMPLETE. Real PostgreSQL full suite: 77 passed, 5 warnings in 949.32s (0:15:49).
> All seven agreed A6 scenario groups PASS. Historical blocked/failed attempts
> below are retained as an audit trail and are superseded by this final run.

# Milestone progress

## A3-A6 resumed verification — 2026-12-18

**A3 status: BLOCKED.** PostgreSQL connection confirmation: `false`.
The application-root `.env` was read directly without printing its values.
Its saved `DATABASE_URL` is not a PostgreSQL URL. A second sanitized probe
reported `DIAGNOSTIC=NOT_POSTGRESQL`. No connection string, password, key,
or raw connection exception was emitted. The probe was configured for a
one-connection pool with zero overflow and a ten-second connection timeout.

No PostgreSQL migrations, app, or worker were started. PostgreSQL SKIP LOCKED,
retries, stale-job reclaim, per-firm fairness, atomic index_version flip,
idempotent re-processing and SQLite/PostgreSQL differences are **UNVERIFIED**.
No application pool or PostgreSQL behavior changes have been made in this attempt.

Full existing backend suite: `python -m pytest -q --tb=no`.
Actual summary: **12 failed, 50 passed, 3 warnings in 39.17s**; exit code 1.
This suite uses SQLite fixtures and is not PostgreSQL validation. Failures
remain unresolved; raw captured test output was suppressed to protect secrets.

A4 citation viewer, A5 member management, and A6 seven demo scenarios remain
pending and **UNVERIFIED** in this run. Stopped at A3 as requested when blocked.
Next action: save the Supabase Session pooler URL in the application-root
`.env` at `D:\practice-desk\practice-desk\.env`, then repeat the safe probe.

## M0 — assignment, fixtures, and architecture proposal

**Status:** Complete and approved. No application code was written during M0.

### Completed

- Read the complete four-page assignment brief supplied in the task.
- Confirmed the workspace did not contain `docs/ASSIGNMENT.md` or `fixtures/`.
  Unpacked the provided ZIP byte-for-byte into `fixtures/`, preserving the
  three client folders. The `04_OCR_And_Recovery` folder remains cross-client
  test material. Fixture contents are read-only.
- Created the requirements checklist, full fixture inventory, and architecture
  plus repository proposal.
- Recorded the RAM estimates as planning budgets only; no runtime/build
  measurements or deployment claims are made.

### Files created

- `docs/REQUIREMENTS_CHECKLIST.md`
- `docs/FIXTURE_INVENTORY.md`
- `docs/ARCHITECTURE_PROPOSAL.md`
- `PROGRESS.md`

The 16 extracted fixture files are listed in `docs/FIXTURE_INVENTORY.md` and
are not modified application deliverables. After M0 approval, the complete
four-page brief was added as `docs/ASSIGNMENT.md`.

### Verification commands and observations

1. `Get-ChildItem -Path .\fixtures -Recurse -File | Measure-Object`
   - Expected/observed: 16 files (15 fixture inputs plus `README.txt`).
2. `Get-ChildItem -Path .\fixtures -Recurse -File | Select-Object FullName,Length`
   - Observed: all three client folders and the cross-client OCR/recovery
     folder are present; sizes are documented in the inventory.
3. Python 3.14 structural inspection decoded ASCII85/Flate PDF streams, counted
   page dictionaries and checked image dimensions/text operators.
   - Observed: 12 PDFs; 11 parseable PDFs with 45 pages total; the damaged PDF
     has zero parseable pages; 3 raster images.
4. No project test suite or runnable application exists at M0, so no pytest,
   build, or app test was claimed as passed. The fixture structure checks are
   inventory verification, not application tests.

### M0 source note

`docs/ASSIGNMENT.md` was absent initially and has since been transcribed from
the complete brief supplied in the task.

## M1 — backend foundation, identity and workspace authorization

**Status:** Complete.

### Completed

- Added the complete four-page assignment brief at `docs/ASSIGNMENT.md` and
  reconciled the checklist/architecture notes.
- Added SQLAlchemy models and an Alembic migration for users, firms,
  memberships, expiring firm invitations, client workspaces and
  workspace assignments. Workspace assignment foreign keys carry the firm ID
  so cross-firm references are rejected by the database.
- Added PBKDF2 password storage, signed expiring bearer tokens, signup/login,
  firm creation, invite issuance and acceptance, workspace listing/creation,
  member assignment, and one central workspace authorization dependency.
- Signup without an invitation creates a new firm and owner membership;
  accepting an invitation is the only signup path into an existing firm.
- Added tests for independent firm signup, authentication, invitation
  acceptance/replay/email matching, owner-only management, unassigned
  accountant denial, client workspace scope, and cross-firm denial.
- Added `.gitignore` entries for the local virtual environment, test caches,
  environment secrets and SQLite files. The dependency environment was placed
  in the workspace `.venv` because the system drive ran out of space.

### Files created or modified

- `docs/ASSIGNMENT.md`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `docs/ARCHITECTURE_PROPOSAL.md`
- `PROGRESS.md`
- `.gitignore`
- `.vscode/settings.json`
- `backend/requirements.txt`
- `backend/alembic.ini`
- `backend/app/__init__.py`
- `backend/app/config.py`
- `backend/app/database.py`
- `backend/app/models.py`
- `backend/app/security.py`
- `backend/app/schemas.py`
- `backend/app/authz.py`
- `backend/app/api.py`
- `backend/app/main.py`
- `backend/migrations/env.py`
- `backend/migrations/script.py.mako`
- `backend/migrations/versions/4126e8402edb_create_identity_and_client_workspace_.py`
- `backend/tests/conftest.py`
- `backend/tests/test_authz.py`

### Commands and observed verification

Run from the workspace root:

```powershell
& '.\.venv\Scripts\python.exe' -m pip install --no-cache-dir -r 'backend\requirements.txt'
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q } finally { Pop-Location }
```

Observed pytest result: **10 passed**. The current FastAPI/Starlette test client
emits one deprecation warning recommending `httpx2`; it did not fail the tests.

Migration consistency/reversibility was checked against a temporary SQLite
database using `alembic upgrade head`, `alembic check`, `alembic downgrade
base`, then `alembic upgrade head`. Observed: **“No new upgrade operations
detected.”** and successful upgrade/downgrade/re-upgrade. No PostgreSQL server
was available, so PostgreSQL runtime behavior has not been exercised yet.

Pylance syntax checks reported no syntax errors for the changed Python sources
and generated migration. Pylance import diagnostics still report FastAPI
unresolved because its current selected interpreter remains
`C:\Python314\python.exe`; the project `.venv` contains FastAPI and is used by
the passing pytest run. Workspace interpreter selection did not change in the
Pylance environment service during this session.

### Scope boundary

M1 only: no upload, extraction, processing worker, search/RAG, frontend, or
deployment has been implemented. M2 remains the next milestone; wait for the
user to say “continue” before starting it.

## M2 — upload, validation, storage, deduplication and status

**Status:** Complete.

### Completed

- Added the document model and migration with tenant-bearing firm/client IDs,
  SHA-256 hash, MIME/magic type, size, page count, private stored path,
  Queued status, optional failure fields and workspace uniqueness.
- Added PDF/PNG/JPEG magic-byte detection, PDF parsing/page bounds, image
  readability checks, 20 MiB default file limit, 100-page default PDF limit,
  and configurable 50-PDF workspace limit.
- Added authorized batch upload, per-workspace exact-byte deduplication,
  private filesystem storage, HTTP 202 responses, document list/status routes,
  and cross-workspace/cross-firm isolation.
- Added `.env.example` for server secrets and M2 storage/limit settings.

### Files created or modified

- `.env.example`
- `backend/requirements.txt`
- `backend/app/config.py`
- `backend/app/models.py`
- `backend/app/upload.py`
- `backend/app/schemas_upload.py`
- `backend/app/api.py`
- `backend/migrations/versions/c37aaaa7c3e3_add_upload_documents.py`
- `backend/tests/conftest.py`
- `backend/tests/test_authz.py`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Commands and observed verification

```powershell
& '.\.venv\Scripts\python.exe' -m pip install --no-cache-dir -r 'backend\requirements.txt'
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q } finally { Pop-Location }
& '.\.venv\Scripts\python.exe' -m compileall -q 'backend\app' 'backend\tests' 'backend\migrations'
```

Observed pytest result: **13 passed**. Two warnings remain:
FastAPI/Starlette's test-client deprecation warning and a deprecated
Starlette `HTTP_422_UNPROCESSABLE_ENTITY` status alias. Neither failed M2.

A temporary SQLite database completed M2 migration upgrade, `alembic check`,
downgrade to M1, and re-upgrade to M2. Output reported:
**“No new upgrade operations detected.”**

Fixture coverage in M2 includes magic-type rejection, a damaged PDF fixture,
same bytes with a renamed filename, cross-workspace isolation and cross-firm
dedup separation. No extraction, queue worker or M3 processing behavior was
claimed.

## M3 — extraction pipeline

**Status:** Complete.

### Completed

- Added persisted extraction records keyed by firm, client and document.
- Added PyMuPDF native-text/word extraction and reading-order page
  transcription with document/page/bbox/anchor fields.
- Added pdfplumber table extraction with page, table index and bbox data.
- Added invoice parsing for vendor, invoice/credit number, date, currency,
  line items and reported/computed totals. Mismatches are warnings only.
- Added low-confidence/ambiguous review flags and Tesseract image-to-data
  support controlled by `TESSERACT_CMD` or PATH discovery.
- Added authorized extraction and JSON export routes.

### Files created or modified

- `backend/app/extraction.py`
- `backend/app/models.py`
- `backend/app/schemas_upload.py`
- `backend/app/api.py`
- `backend/app/config.py`
- `backend/requirements.txt`
- `.env.example`
- `backend/migrations/versions/82a8eb43c224_add_extraction_outputs.py`
- `backend/tests/test_extraction.py`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Verification

```powershell
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q } finally { Pop-Location }
& '.\.venv\Scripts\python.exe' -m compileall -q 'backend\app' 'backend\tests' 'backend\migrations'
```

Observed pytest result: **31 passed**. The suite extracted 11 parseable PDF
fixtures, 3 raster fixtures, damaged-PDF behavior, invoice mismatch handling,
credit-negative preservation, and authorized JSON export.

Tesseract was not installed or discoverable on this Windows environment:
`shutil.which("tesseract")` returned `None`; the Python wrapper is installed,
but OCR could not be executed. Raster fixtures therefore return explicit
`ocr_unavailable` review warnings instead of guessed text. Native-text PDFs,
tables and the 24-page agreement extraction run without Tesseract.

## M4 — processing queue and worker

**Status:** Complete.

### Completed

- Added persisted `ProcessingJob` rows with queued/processing/succeeded/failed
  state, attempt count, maximum attempts, stage/error fields, lease owner,
  lease expiry, backoff time and timestamps.
- Added a separate `backend/worker_main.py` process entrypoint.
- Added stale lease reclamation and configurable `JOB_LEASE_SECONDS`.
- Added bounded exponential backoff and `JOB_MAX_ATTEMPTS`.
- Added `TRANSIENT_FAIL_FIRST_ATTEMPTS` demo failure injection.
- Added idempotent extraction upsert/delete-then-insert behavior per document.
- Added round-robin firm selection and configurable `PER_FIRM_OCR_SLOTS`.
- Added an authorized job-status endpoint showing document/job status, attempt
  count, failure stage and next retry time.
- Upload now creates one processing job alongside each new document.

### Files created or modified

- `backend/app/worker.py`
- `backend/worker_main.py`
- `backend/app/models.py`
- `backend/app/config.py`
- `backend/app/api.py`
- `backend/app/extraction.py`
- `backend/tests/test_worker.py`
- `backend/migrations/versions/b52f3564d4ad_add_processing_jobs.py`
- `.env.example`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Commands and observed verification

```powershell
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q 'tests/test_worker.py' } finally { Pop-Location }
& '.\.venv\Scripts\python.exe' -m compileall -q 'backend\app' 'backend\tests' 'backend\migrations'
```

Observed worker tests: **5 passed**. Full M1-M4 suite: rerun as the final M4
verification below.

The M4 migration upgrade, `alembic check`, downgrade to M3 and re-upgrade
passed on SQLite. The migration head includes the processing job table.

### M4 limitation

The worker uses SQLAlchemy `FOR UPDATE SKIP LOCKED` on PostgreSQL; SQLite tests
use the same ordered claim logic without database row-lock support. PostgreSQL
runtime claiming was not exercised because no PostgreSQL server is available.

### Final M4 verification

Observed combined M1-M4 pytest result: **36 passed**.
The migration cycle upgrade/check/downgrade/re-upgrade completed successfully.
Final Python compileall completed successfully.

## M5 — hybrid retrieval and answer generation

**Status:** Complete.

### Completed

- Added document chunks with page range, parent section, neighbor IDs,
  bbox/text anchor, indexed flag and chunk embedding.
- Added Ready-only, firm/client-scoped chunk indexing and per-workspace
  `index_version`.
- Added clause/heading-aware chunk splitting and neighbor-preserving context.
- Added hybrid lexical scoring plus deterministic 384-dimension embeddings
  with reciprocal rank fusion.
- Added chat and chat-history routes scoped to firm and client.
- Added top-k evidence assembly, exact no-answer text, Gemini REST integration,
  server-side untrusted-document delimiters and chunk-ID validation.
- Added extractive fallback and cross-document conflict detection.

### Files created or modified

- `backend/app/retrieval.py`
- `backend/app/indexing.py`
- `backend/app/conflicts.py`
- `backend/app/models.py`
- `backend/app/schemas_upload.py`
- `backend/app/api.py`
- `backend/app/worker.py`
- `backend/tests/test_retrieval.py`
- `backend/migrations/versions/afdad2900274_add_retrieval_chunks_and_chat.py`
- `.env.example`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Verification
Observed full M1-M5 pytest result: **41 passed**.
The M5 migration upgrade/check/downgrade/re-upgrade completed successfully.
Python compileall succeeded.

### M5 limitations

- At the M5 checkpoint, embeddings were deterministic hashed token vectors,
  not pretrained; this limitation was superseded by A2 below.
- PostgreSQL FTS/pgvector SQL is not yet implemented; this milestone uses
  SQLAlchemy/Python hybrid scoring to keep local tests portable.
- Gemini is optional and server-side; without `GEMINI_API_KEY` or when the
  request fails, ranked extractive passages are returned.

## M6 — search cache and stale-evidence invalidation

**Status:** Complete.

### Completed

- Added a process-local TTL/LRU cache for reusable query embeddings.
- Added cache keys containing firm, client, normalized query, document scope,
  top-k, index version, embedding model, LLM model and prompt version.
- Added `cache: HIT|MISS` and `compute_time_ms` fields on chat responses.
- Added document removal and tenant-authorized index invalidation.
- Clearing cache on removal prevents stale evidence from surviving deletion.
- Added cache unit tests for tenant separation, index-version separation,
  LRU eviction and TTL expiry.

### Files created or modified

- `backend/app/search_cache.py`
- `backend/app/api.py`
- `backend/app/config.py`
- `backend/tests/test_search_cache.py`
- `backend/tests/test_retrieval.py`
- `.env.example`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Verification

```powershell
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q } finally { Pop-Location }
& '.\.venv\Scripts\python.exe' -m compileall -q 'backend\app' 'backend\tests' 'backend\migrations'
```

Observed final M1-M6 pytest result: **44 passed**.
Python compileall succeeded.

### M6 limitations

The cache is process-local and bounded per API process. Multiple API instances
do not yet share cache entries. The key includes index version and removal
clears the process cache, while Ready indexing increments the workspace index
version; stale evidence is therefore not reused by chat after that version
change even if an old entry remains in another process's cache.

## M7 — frontend integration

**Status:** Complete.

### Completed

- Added a Vite React/TypeScript/Tailwind frontend.
- Added login and signup screens.
- Added always-visible firm/client selection and Firm › Client banner.
- Added client-workspace creation for owner/admin users.
- Added batch upload, live status polling, document selection and extraction
  viewing.
- Added transcription, table, structured-field and warning panels.
- Added per-client chat scope, citations, cache indicators, conflict display
  and response timing.
- Added CORS configuration for the local Vite origin.

### Files created or modified

- `frontend/package.json`
- `frontend/tsconfig.json`
- `frontend/vite.config.ts`
- `frontend/index.html`
- `frontend/.env.example`
- `frontend/src/main.tsx`
- `frontend/src/App.tsx`
- `frontend/src/api.ts`
- `frontend/src/components.tsx`
- `frontend/src/styles.css`
- `frontend/src/vite-env.d.ts`
- `backend/app/api.py`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Commands and observed verification

```powershell
cd frontend
npm install
npm run build
npm run dev -- --host 127.0.0.1
```

Production build observed: `✓ built` with `dist/index.html`, CSS and JS assets.
Backend health, signup, protected firms and CORS preflight were verified on
`127.0.0.1:8000` and `127.0.0.1:5173`.

Final backend suite: **44 passed**.
Frontend build: **passed**.

### M7 limitation

Member invitation/assignment management is not fully represented by dedicated
frontend controls; the backend endpoints exist, and M7 is a single-screen
client/document/evidence integration rather than a complete administration UI.

## M8 — deployment preparation and verification

**Status:** Deployment configuration complete; live deployment not verified.

### Completed

- Added an API Dockerfile with Tesseract and Alembic startup.
- Added a separate worker Dockerfile.
- Added frontend nginx Docker packaging.
- Added a PostgreSQL/API/worker/frontend Docker Compose stack.
- Added Render service definitions for separate API, worker and frontend.
- Added repeatable demo seed script and deployment documentation.
- Added safe environment examples with no credentials.

### Local verification

- Railway CLI is installed but unauthorized: its saved login is invalid.
- Docker client is available, but the Linux Docker engine was not running.
- `docker compose config` succeeded and resolved API, worker, frontend and
  PostgreSQL services.
- Seed script on temporary SQLite: 2 firms, 3 client workspaces and 4 users.
- Full pytest suite: 44 passed.
- Frontend production build: passed.
- Temporary seed database was removed.

### Files created

- `backend/Dockerfile`
- `backend/worker.Dockerfile`
- `backend/seed_demo.py`
- `frontend/Dockerfile`
- `frontend/nginx.conf`
- `docker-compose.yml`
- `render.yaml`
- `deploy/README.md`
- `.dockerignore`
- `docs/REQUIREMENTS_CHECKLIST.md`
- `PROGRESS.md`

### Deployment limitation

No live URL is claimed. Public deployment requires a valid provider account,
managed PostgreSQL credentials, persistent upload storage, CORS origin,
secret key and clean-browser verification. Docker image build and hosted
migrations remain unverified in this environment.

## M9 — design, README and evaluation documentation

**Status:** Complete.

### Added

- Top-level `HLD/SYSTEM_DESIGN.md`
- Top-level `HLD/COMPONENT_ARCHITECTURE.md`
- Top-level `LLD/DATA_MODEL.md`
- Top-level `LLD/ER_DIAGRAM.md`
- Top-level `LLD/API_CONTRACTS.md`
- Top-level `LLD/AUTHORIZATION.md`
- Top-level `LLD/JOB_STATE_MACHINE.md`
- Top-level `LLD/DEDUP_AND_CITATIONS.md`
- Top-level `LLD/CACHE_AND_SEQUENCE.md`
- Root `README.md`
- Root `IMPLEMENTATION_NOTE.md`
- `evaluation/REPORT.md`
- `evaluation/IMPLEMENTATION_REPORT.md`

### Documentation scope

All design and report statements distinguish implemented behavior from
unimplemented dependencies. Gemini has since been verified locally; live
deployment, Tesseract accuracy, PostgreSQL runtime, pgvector and clickable
original-citation behavior remain unverified.

### M9 verification

Observed pytest result: **44 passed**.
Observed frontend build: **passed**.
All HLD, LLD, README, implementation and evaluation files were created and
inventory-checked. Docker/live hosting remain M8 limitations.

## M10 — final audit

**Status:** Complete with honest gaps.

### Final verification

- Full pytest suite after Gemini follow-up: **51 passed, 2 warnings**.
- Frontend production build: **passed**.
- Python compileall: **passed**.
- Docker Compose configuration: **passed**.
- No application TODO/mock/NotImplemented scan matches in backend or frontend
  source.
- Local Gemini model, fixture-chat and fallback paths are verified below.
- Live deployment, PostgreSQL runtime, Tesseract OCR, pgvector and public
  repository submission remain unverified.

### Added

- `M10_AUDIT.md`
- Original-document authorized serving route.
- Existing-extraction re-index/Ready repair.
- Stronger Gemini relationship/role instructions.
- Original-link tenant isolation test.

## M10 gap follow-up — priority 1: local Tesseract OCR

**Historical status before A1:** Blocked before OCR execution; this was the
state before Tesseract was installed and configured.

- Downloaded the UB-Mannheim Tesseract 5.4.0 Windows installer to
  `D:\PracticeDeskTools`. Its SHA-256 matched the winget manifest:
  `c885fff6998e0608ba4bb8ab51436e1c6775c2bafc2559a19b423e18678b60c9`.
- Chocolatey installation failed because the system drive had only 0.11 GB
  free. The winget user-scope package reports no applicable installer.
- Launching the verified installer requires OS elevation
  (`0x800702E4`). The executable is not installed; no OCR was run.
- Targeted extraction regressions were run from `backend`:

  ```powershell
  Push-Location 'backend'
  try { & '..\.venv\Scripts\python.exe' -m pytest -q 'tests\test_extraction.py' } finally { Pop-Location }
  ```

  Observed: `18 passed, 1 warning in 4.15s`. These tests exercise the existing
  OCR-unavailable review fallback, not OCR recognition or accuracy.
- To resume this item, install the downloaded binary with an authorized
  elevated session at `D:\PracticeDeskTools\Tesseract-OCR`, set
  `TESSERACT_CMD` to its `tesseract.exe`, then rerun the real scanned and
  handwritten fixture checks. Do not treat the fallback test as OCR evidence.
- The `.env.example` Gemini-key sample was replaced with a non-secret
  placeholder; no key value is included in this report.

## Gemini integration follow-up

**Status:** Local live calls and failure fallback verified. The API key was
never printed, logged, or added to reports.

- `backend/app/config.py` loads the optional project-root `.env` with
  `override=False`; process/host environment variables remain authoritative.
  Backend and worker share this configuration. `python-dotenv` is in backend
  requirements, and `.env` is ignored by `.gitignore`.
- The safe config probe reported only:

  ```text
  key present: true
  model: gemini-3.5-flash-lite
  ```

- `gemini-3.8-flash` timed out without an HTTP response. The Gemini
  `generateContent` model-list endpoint returned HTTP 200; the full returned
  model list is recorded in `evaluation/REPORT.md`.
- `gemini-3.5-flash-lite` returned HTTP 200 to the live prompt `Reply with the
  word OK`, with response `OK.`. The configured default was updated to this
  responding model in code, `.env.example`, README and docs; local `.env` was
  updated only after checking its model setting.
- Four live chat requests over Ready/indexed text-bearing Juniper and Meridian
  fixture documents returned HTTP 200. Server-side validation confirmed each
  cited chunk ID belonged to the retrieved evidence; LLM context was limited
  to top-k chunks and chunk counts/sizes were logged. The Meridian answer kept
  bill-to, seller, manufacturer and GST registrant distinct and did not infer
  a GSTIN. At that earlier run, the timber and registration scans were not
  included because OCR was unavailable. A1 later indexed those scans and ran
  local extractive questions; those were not Gemini calls.
- Invalid-key failure: provider returned HTTP 400; local chat returned HTTP
  200 with extractive mode, `fallback=true` and a citation. Simulated timeout
  also returned a cited extractive fallback with `fallback=true`. Real
  settings were restored and the safe config probe remained key-present with
  `gemini-3.5-flash-lite`.
- Repository secret scan reported only `.env:14`; it printed no value.
  `.env.example`, `.dockerignore` and `render.yaml` had no secret-like
  findings, and `.env` is covered by `.gitignore`. Captured full-test output
  contained neither the key nor fixture document text. No persisted log files
  were found.
- Full backend test command: `python -m pytest -q`; observed
  `51 passed, 2 warnings in 10.03s`.
- At this M10 checkpoint, OCR-dependent scans, PostgreSQL runtime and
  deployment remained unverified; A1 OCR results are recorded below.

## A1 — real OCR, indexing and scan questions

**Status:** Complete. A2 is recorded below.

- Application configuration loaded `TESSERACT_CMD` from the project `.env`;
  `pytesseract.get_tesseract_version()` printed `5.4.0.20240606`.
- Uploaded, extracted and indexed six real fixtures through the local API
  using temporary SQLite and storage. Gemini was disabled in this harness;
  no fixture content was sent to an external provider.
- Observed OCR output (mean confidence is the arithmetic mean of valid
  word-level confidences; review threshold is below 70):
  - Juniper timber scan, pages 1–2: OCR, 403 words / 86.54 mean / 50 review
    flags; 307 words / 90.69 mean / 18 review flags.
  - Meridian manufacturer registration scan, page 1: OCR, 205 words / 92.06
    mean / 9 review flags.
  - Cedar mixed handwritten receiving log: page 1 native text; page 2 OCR,
    160 words / 88.41 mean / 15 review flags.
  - Scanned invoice PNG: OCR, 51 words / 90.86 mean / 4 review flags.
  - Handwritten timber PNG: OCR, 413 words / 87.90 mean / 40 review flags.
  - Rotated handwritten timber JPEG: OCR, 857 words / 36.08 mean / 749
    review flags; its transcription is largely unreadable and needs visual
    review. No handwriting was inferred or corrected.
- Juniper local extractive answer cited Cedarline Timber Company as the
  supplier. The OCR GSTIN candidates (`05DEMOX0205T1ZX`, confidence 61;
  `0SDEMOX0205T1ZX`, confidence 47) are ambiguous and were not accepted as a
  verified GSTIN.
- Meridian local extractive answer cited Arcbeam Rolling Works as the legal
  manufacturer name. The OCR GSTIN candidate (`OSDEMOXO105A1ZX`, confidence
  50) is ambiguous and was not accepted as a verified GSTIN.
- The three returned Juniper citation chunk IDs and the one Meridian citation
  chunk ID were each checked against the temporary database: document was
  Ready, chunk indexed, and document scope matched. IDs are listed in
  `evaluation/REPORT.md`.
- The rotated JPEG exposed `_first_match` failing on a matched currency
  symbol with no capture group. It now returns the full match in that case;
  a focused parser test was added. The raster-fixture test now checks both
  real OCR and the existing OCR-unavailable fallback.
- Full backend pytest: **52 passed, 2 warnings in 28.53s**. Warnings are the
  existing Starlette/httpx test-client and HTTP 422 alias deprecations.

## A2 — real embeddings, re-index and retrieval checks

**Status:** Complete. A2 only; waiting for “continue” before starting A3.

- Replaced the deterministic hash-vector prototype with FastEmbed CPU/ONNX
  `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions). Embeddings
  persist their model ID, and the extraction route re-indexes chunks with a
  missing or stale model ID. Search-cache keys include the model ID.
- The model produced a normalized 384-dimensional vector (L2 norm 1.0).
  FastEmbed reports approximately 90 MB of model files. On this machine, cold
  model initialization/download took 28.212 s; warm query embedding latency
  was 8.16 ms p50 / 9.03 ms p95 over 30 calls. Process RSS was 85.2 MB before
  load, 207.9 MB after model load, and 209.3 MB after queries. This is a
  standalone local process measurement, not a deployed-container guarantee;
  separately running API and worker processes each need memory for a model.
- Re-indexed the real fixtures locally: 14 usable documents, 83 chunks, all
  Ready and tagged with the configured model; indexing took 27.86 s.
- Real-model retrieval checks, with citations checked against indexed chunks:
  - Buried clause in the Cedar 24-page agreement: PASS. Retrieved the remedy
    deadline “14 calendar days” on page 13; validated page 13 chunk
    `f6519376-393f-4763-a468-1fe482ff57fa`, page 12 chunk
    `13f50d1a-df57-4eb2-8b20-7b05eac560ca`, and page 11 chunk
    `c461b2a7-8565-441d-83c0-361039f7dc18`.
  - No-answer question (“Who won the 2032 Nobel Prize for quantum biology?”):
    PASS. Exact response `Not found in the indexed documents.`; zero citations.
  - Exact GSTIN query `05DEMOX0441J1ZX`: PASS. Returned the exact value from
    the Juniper steel invoice; validated page 2 chunk
    `b653235a-7326-4d09-acfd-e90f4621fe2e` and page 1 chunk
    `493184d0-4845-4a3e-8bd1-c417ca415a75`.
- Added single-flight model initialization to avoid duplicate concurrent cold
  loads within a process. Targeted embedding/retrieval tests and the model
  runtime checks passed.
- Focused retrieval tests: **14 passed in 4.00s**.
- Full backend pytest: **55 passed, 1 warning in 29.60s**. The remaining
  warning is the existing Starlette HTTP 422 alias deprecation. `pip check`
  reported no broken requirements.

## Deployment memory and embedding providers

**Status:** Implemented; Docker image build itself remains unverified because
the Docker Desktop Linux engine is unavailable in this workspace.

- Added `WORKER_IN_API_PROCESS=true` to run a managed worker thread in the API
  process. The model remains lazy and is shared by indexing and query
  embeddings. Docker Compose and the Render blueprint select this mode; the
  separate Compose worker is available through the `separate-worker` profile.
- Measured Windows process working set after real local-model inference:
  separate API **256.9 MB**, separate worker **255.8 MB** (sum **512.7 MB**);
  API with its in-process worker running and both query/document embedding
  **264.4 MB**. These measurements do not certify a Docker/Render peak.
- Backend Dockerfiles now pre-download the default MiniLM model into
  `/opt/fastembed` during image build and set that as the runtime cache. Build
  args and runtime model configuration are aligned. Compose configuration
  validates, but the images could not be built because the daemon endpoint
  `dockerDesktopLinuxEngine` was unavailable.
- Added `EMBEDDING_PROVIDER=local|gemini`. The hosted option calls
  `gemini-embedding-2`; its request formatting is tested with a mocked API
  response, not a live provider request. If index or query embeddings are
  unavailable, indexing keeps chunks and chat reports a `keyword_only`
  retrieval mode, displayed as “Keyword-only fallback (embeddings unavailable)”.
- Focused backend tests: **30 passed in 5.06s**. Full backend pytest:
  **62 passed, 1 warning in 33.19s**. Frontend production build succeeded.
  `pip check` reported no broken requirements. The one warning is the existing
  Starlette HTTP 422 alias deprecation.

## A3 — PostgreSQL verification attempt

**Status:** BLOCKED. Stopped before running migrations or starting API/worker
against PostgreSQL because neither configured database route was usable.

- Docker daemon check failed: `dockerDesktopLinuxEngine` was not available.
- The `.env` has a `DATABASE_URL` value configured, but a safe connection probe
  failed with `OperationalError` during DNS resolution of the configured host.
  After the user confirmed updating `.env`, a direct `.env`-only probe still
  reported `DOTENV_FILE_DNS=UNRESOLVED`; the process environment has no
  `DATABASE_URL` override. No URL, hostname, username, password, or connection
  string was printed.
- Therefore Neon migrations, API/worker operation, full tests on PostgreSQL,
  queue locking/retries/recovery/fairness, index-version atomicity,
  re-processing idempotency, and SQLite/PostgreSQL runtime differences are
  **UNVERIFIED**. The test suite below ran with its existing SQLite test
  fixture, not PostgreSQL. `pgvector` is not used by this application.
- A2 follow-up: one real Gemini request succeeded using
  `gemini-embedding-2`; observed output was model `gemini-embedding-2`,
  **768 dimensions**, vector present. The key was read from the environment and
  never printed. The A2 Docker bake is implemented but remains unverified
  because the Docker daemon is unavailable.
- Full backend pytest after the A3 attempt: **62 passed, 1 warning in
  47.50s** (SQLite fixture). Warning: existing Starlette HTTP 422 alias
  deprecation.
- `.env` is ignored by Git (`git check-ignore .env` succeeded).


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
