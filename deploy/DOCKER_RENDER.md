# Backend Docker and Render deployment

Verified hosted API: https://practice-desk-api-f536.onrender.com
API docs: https://practice-desk-api-f536.onrender.com/docs

The Render service is live on the free plan. The local frontend currently uses
this API. Local Docker was verified and then stopped to avoid competing queue
workers with separate upload storage. For simultaneous local/cloud use,
configure separate databases or implement shared object storage first.

## Run on this device

From the repository root:

```powershell
docker compose -f compose.backend.yml up -d --build
```

The backend is available at http://127.0.0.1:8003 and its API docs at
http://127.0.0.1:8003/docs. It uses the database configured privately in `.env`.
Uploads persist in a Docker named volume. The API includes its queue worker.
Tesseract and the local embedding model are installed in the image.

Stop the container with `docker compose -f compose.backend.yml stop`.
Do not add `-v` to a down command unless you intend to delete uploaded files.
To use the existing local frontend with this backend, set its `.env` value
`VITE_API_BASE_URL=http://127.0.0.1:8003`, then restart Vite.

The container runs as an unprivileged user. Secret settings are injected at
runtime; neither `.env` nor local data is copied into the image or Git.

## Render free demo

The root `render.yaml` defines one Docker backend on Render's free plan.
Connect `https://github.com/Srishti-001/practice-desk` as a Blueprint, or create
a Docker Web Service with these settings:

| Setting | Value |
|---|---|
| Branch | main |
| Docker context | backend |
| Dockerfile | backend/Dockerfile |
| Health check | /health |
| Plan | Free |

Set `DATABASE_URL` privately to the Supabase Session pooler URL. Set a private
random `PRACTICE_DESK_SECRET_KEY` (the Blueprint generates one). Set
`CORS_ALLOWED_ORIGINS` to the frontend's exact origin; local development can
use `http://127.0.0.1:5173,http://localhost:5173`. Keep all secrets in Render's
environment settings. Do not add them to Git or Docker build arguments.

The image runs migrations, then binds Uvicorn to Render's `PORT`. An API
worker thread processes jobs; do not add another worker for this configuration.
The model is baked into the image so indexing does not require a model download
on startup. Gemini is optional; add its key privately only if needed.

**Free-plan limitation:** Render's upload filesystem is temporary. Originals
can be lost on restart, redeploy or spin-down while their database rows remain.
Such original/citation links then become unavailable. Use this plan for a
disposable demo and re-upload fixtures as needed. A durable deployment needs
a persistent disk on a compatible paid service or an implemented object-storage
backend. Supabase PostgreSQL alone does not persist uploaded originals.

Verify `/health`, login, a real fixture upload progressing to Ready, extraction,
chat and original citation access before claiming a hosted deployment works.

Sources: https://render.com/docs/docker, https://render.com/docs/free,
https://render.com/docs/disks, https://render.com/docs/health-checks.
