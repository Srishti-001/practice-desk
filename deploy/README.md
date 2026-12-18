# Deployment

## Repeatable Docker Compose deployment

The repository includes a local production-shaped Docker Compose setup:

```powershell
docker compose up --build
```

Services:

- API: `http://127.0.0.1:8000`
- Frontend: `http://127.0.0.1:8080`
- PostgreSQL: `127.0.0.1:5432`
- Queue worker: in the API process by default; optional separate worker profile

The API container runs `alembic upgrade head` before starting Uvicorn. The
in-process worker uses the same database and storage configuration.

`WORKER_IN_API_PROCESS=true` runs the worker in a managed API thread so both
roles share one lazily loaded embedding model. The Render blueprint enables
this mode and omits the second service for smaller instances. For separate local
containers, set `WORKER_IN_API_PROCESS=false` and enable the
`separate-worker` Compose profile.

Both backend Dockerfiles bake `sentence-transformers/all-MiniLM-L6-v2` into
`/opt/fastembed` during image build. This moves the model download to build
time; local embedding inference does not contact the model registry at
startup. Rebuild with the matching `EMBEDDING_MODEL` build argument to use a
different local model; the image sets that same model as its runtime default.

`EMBEDDING_PROVIDER=local` uses the baked CPU/ONNX model. Setting it to
`gemini` selects hosted `gemini-embedding-2` and requires `GEMINI_API_KEY`.
When embeddings are unavailable, indexing keeps chunks searchable by keyword
and chat labels the retrieval mode as keyword-only.

Local Windows RSS measurements after loading the real model:

| Setup | RSS |
|---|---:|
| API process with query embedding | 256.9 MB |
| Separate worker process with document embedding | 255.8 MB |
| Two-process total | 512.7 MB |
| API with in-process worker running, one shared model | 264.4 MB |

The single-process measurement used a live FastAPI `TestClient`, the worker
thread and a temporary SQLite database. These are workspace process
measurements, not container peak-memory or provider-tier certification. Docker
image builds were not run because the Docker Desktop Linux engine is unavailable.

## Seed demo accounts

Set `DATABASE_URL` and run:

```powershell
cd backend
python seed_demo.py
```

The script creates two firms, three firm-A client workspaces, one member in
firm B, an owner/accountant/client in firm A and a client assignment. Demo
password defaults are environment-configurable and must be replaced in a live
deployment.

## Provider configuration

`render.yaml` declares a single-process API and frontend. Set database, secret,
embedding provider, CORS and API URL values in provider secrets.
`CORS_ALLOWED_ORIGINS` must contain the deployed frontend origin. No
credentials are committed.

## Deployment status

Live deployment was not completed in this session because Railway's saved login
was invalid and Docker Desktop's Linux engine was not running. Docker image
build, public browser verification and provider-hosted migration/seed execution
remain explicitly unverified.
