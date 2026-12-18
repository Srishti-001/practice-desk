# Component Architecture

## Runtime processes

### Frontend

- React 19, TypeScript and Tailwind/Vite.
- SessionStorage bearer token.
- Firm and client selector; document status polling every three seconds.
- Chat result cache indicator and compute time.

### API

- FastAPI routes.
- Central `get_workspace_access` dependency.
- PBKDF2 password hashing and HMAC bearer tokens.
- SQLAlchemy and Alembic.

### Worker

- Separate Python process.
- Claims persisted jobs.
- Reclaims expired leases.
- Calls extraction and indexing.
- Uses transient-failure injection for demos.

## Shared resource boundaries

Upload storage and PostgreSQL are shared across API/worker processes. API
instances use a process-local cache; stale evidence is bypassed through index
version keys and removal clearing. A production shared cache is not implemented.

## Scaling separately

- API scale: authentication, uploads and chat traffic.
- Worker scale: extraction/indexing backlog.
- PostgreSQL scale: metadata, jobs and retrieval records.
- Storage scale: original documents and export/citation access.
- OCR: optional dedicated worker pool with per-firm slots.
