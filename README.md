# Practice Desk

Hosted backend: https://practice-desk-api-f536.onrender.com
API docs: https://practice-desk-api-f536.onrender.com/docs


Current local Docker backend: `docker compose -f compose.backend.yml up -d --build`.
API: http://127.0.0.1:8003. See [Docker and Render setup](deploy/DOCKER_RENDER.md).
The configured Render Blueprint deploys the backend only on the free demo plan;
uploaded originals on that hosted plan are temporary.

Practice Desk is a multi-tenant document intelligence prototype for accounting
firms. It provides authentication, firm/client workspaces, document uploads,
background processing, extraction, indexed retrieval and cited chat.

## Architecture summary

- Frontend: React, TypeScript, Tailwind and Vite.
- Backend: FastAPI, SQLAlchemy/Alembic.
- Database: PostgreSQL for production; SQLite for local tests.
- Queue: PostgreSQL table; worker can run in-process or as a separate service.
- Extraction: PyMuPDF, pdfplumber, Pillow and optional Tesseract OCR.
- Retrieval: lexical scoring plus FastEmbed all-MiniLM-L6-v2 embeddings; RRF.
- Answering: Gemini REST if configured, otherwise extractive ranked passages.
- Cache: process-local TTL/LRU query-embedding cache.

Detailed designs are in `HLD/` and `LLD/`.

## Local setup

Backend:

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r 'backend\requirements.txt'
Copy-Item '.env.example' '.env'
$env:PRACTICE_DESK_SECRET_KEY='replace-with-a-long-random-secret'
$env:DATABASE_URL='sqlite:///./practice_desk.db'
$env:WORKER_IN_API_PROCESS='false'
Push-Location 'backend'
& '..\.venv\Scripts\python.exe' -m alembic upgrade head
& '..\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Pop-Location
```

The backend and worker load optional settings from the project-root `.env`.
Existing process/host environment variables take precedence. Keep `.env`
local; `.gitignore` excludes it.

Worker:

```powershell
Push-Location 'backend'
$env:PRACTICE_DESK_SECRET_KEY='replace-with-a-long-random-secret'
$env:DATABASE_URL='sqlite:///./practice_desk.db'
$env:WORKER_IN_API_PROCESS='false'
& '..\.venv\Scripts\python.exe' worker_main.py
Pop-Location
```

Run the standalone worker only when the API was started with
`WORKER_IN_API_PROCESS=false`; otherwise both would consume queue jobs.

Frontend:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev -- --host 127.0.0.1
```

Docker Compose:

```powershell
docker compose up --build
```

Docker availability and daemon status must be verified on the host. Compose
configuration was validated locally; containers were not built here because the
Docker Desktop Linux engine was not running.

## Environment variables

See `.env.example` for the complete list. Secrets must never be committed.
Important values:

- `PRACTICE_DESK_SECRET_KEY`
- `DATABASE_URL`
- `PRACTICE_DESK_STORAGE_DIR`
- `CORS_ALLOWED_ORIGINS`
- `GEMINI_API_KEY`
- `GEMINI_MODEL` (defaults to `gemini-3.5-flash-lite`)
- `TESSERACT_CMD`
- `EMBEDDING_MODEL` (defaults to `sentence-transformers/all-MiniLM-L6-v2`)
- `EMBEDDING_PROVIDER` (`local` by default, or hosted `gemini`)
- `WORKER_IN_API_PROCESS` (set `true` to share one model instance; defaults to
  `false` outside Docker Compose)
- `FASTEMBED_CACHE_PATH` (optional persistent model cache directory)
- `JOB_MAX_ATTEMPTS`
- `JOB_BACKOFF_SECONDS`
- `JOB_LEASE_SECONDS`
- `TRANSIENT_FAIL_FIRST_ATTEMPTS`
- `PER_FIRM_OCR_SLOTS`
- `SEARCH_CACHE_MAX_ENTRIES`
- `SEARCH_CACHE_TTL_SECONDS`

## Input limits

- PDF, PNG and JPEG only; validated by magic bytes, not extension.
- Default maximum file: 20 MiB.
- Default maximum PDF pages: 100.
- Default maximum 50 PDFs per client workspace.
- Limits are configurable in environment variables.

## Extraction and search behavior

PyMuPDF is used for native text and page text. pdfplumber detects tables.
Tesseract `image_to_data` is used only where configured and discoverable.
Missing/low-confidence regions receive `needs_review` and never guessed values.
Invoice totals are reported and compared with extracted line-item sums.
Credit-note negatives are preserved.

`EMBEDDING_PROVIDER=local` uses FastEmbed's CPU/ONNX all-MiniLM-L6-v2 model
(384 dimensions, Apache-2.0). The model files are about 90 MB; ONNX avoids the
multi-hundred-megabyte PyTorch runtime. It loads lazily and is reused per
process. Backend Docker images bake the model into `/opt/fastembed`, so
container startup does not need model-registry access. Set
`FASTEMBED_CACHE_PATH` to select another model cache location. Persisted
embeddings record provider and model IDs; the authorized extraction route
re-indexes stale or missing vectors.

Set `EMBEDDING_PROVIDER=gemini` to use Google's hosted `gemini-embedding-2`
instead; this requires `GEMINI_API_KEY` and sends chunk text to that provider.
The request format follows the
[Gemini embeddings API](https://ai.google.dev/gemini-api/docs/embeddings).
If an embedding provider is unavailable, indexing preserves lexical chunks and
chat labels the degraded mode **Keyword-only fallback (embeddings unavailable)**.

For a 512 MB deployment, set `WORKER_IN_API_PROCESS=true`. The API starts a
managed queue-worker thread, so indexing and query embedding share one lazy
model instance. Docker Compose defaults to this single-process mode. To use
separate API and worker containers, set the flag to `false` and enable the
`separate-worker` Compose profile; each process then needs its own model memory.
In local Windows RSS measurements, the separate API and worker processes used
256.9 MB and 255.8 MB respectively (512.7 MB combined); an API with its
in-process worker running used 264.4 MB. These are workspace measurements, not
container peak-memory certification.

Chat searches only Ready, indexed chunks in the authorized firm/client.
The answer may be Gemini-generated or extractive. Returned chunk IDs are
validated against retrieved evidence. Unsupported answers use exactly:

`Not found in the indexed documents.`

## Tests

```powershell
Push-Location 'backend'
try { & '..\.venv\Scripts\python.exe' -m pytest -q } finally { Pop-Location }
& '.\.venv\Scripts\python.exe' -m compileall -q 'backend\app' 'backend\tests' 'backend\migrations'
```

Frontend:

```powershell
cd frontend
npm run build
```

Migration cycle:

```powershell
Push-Location 'backend'
$env:DATABASE_URL='sqlite:///./practice_desk.db'
& '..\.venv\Scripts\python.exe' -m alembic upgrade head
& '..\.venv\Scripts\python.exe' -m alembic check
Pop-Location
```

## API documentation

FastAPI exposes `/docs` and `/openapi.json` on the API host.
Contract examples are in `LLD/API_CONTRACTS.md`.

## Demo data

The demo seed script creates two firms, three firm-A client workspaces and one
firm-B member:

```powershell
cd backend
$env:DATABASE_URL='sqlite:///./practice_desk.db'
$env:PRACTICE_DESK_SECRET_KEY='replace-this'
python seed_demo.py
```

Demo credentials are environment-configurable. Do not publish real passwords.

## Tools and APIs

- Google Gemini REST API, optional/server-side key.
- Gemini model default: `gemini-3.5-flash-lite`, which returned `OK` in a
  live request. `gemini-3.8-flash` timed out in the same verification run.
- Tesseract OCR via pytesseract, binary optional.
- PyMuPDF and pdfplumber.
- FastEmbed ONNX CPU embeddings using all-MiniLM-L6-v2; the model is cached
  locally and baked into backend Docker images.
- PostgreSQL, SQLAlchemy/Alembic.
- React/TypeScript/Tailwind/Vite.
- Docker, Nginx and Render/Railway-compatible configuration.

## Known limitations

- Tesseract OCR was verified for scanned and handwritten fixtures in A1.
- PostgreSQL was verified against Supabase; pgvector is not used.
- Gemini was verified with a live key in the previous local evaluation.
- Cache is process-local.
- The Render backend is live and verified; free-plan original uploads are temporary.
- Authorized citations open the original page with passage highlights.
- OCR confidence is an indicator, not a measure of transcription accuracy;
  low-confidence and unreadable handwriting still require human review.

## Commit/release instructions

After creating the public repository:

```powershell
git add .
git commit -m "Complete Practice Desk prototype"
git tag -a v1.0.0 -m "Practice Desk submission"
git push origin main --tags
git rev-parse HEAD
```

Submission reports must use the exact commit SHA and live URL only after
Git/provider and browser verification exist.
