# Implementation Report

## What works locally

- User signup creates independent firms.
- Invitations can add users to an existing firm.
- Firm and client isolation is enforced in workspace routes.
- PDFs/PNGs/JPEGs are validated by magic bytes.
- SHA-256 deduplication is workspace-scoped.
- Document status and extraction JSON are tenant-authorized.
- Processing jobs persist and recover stale leases in local tests.
- Native-text PDF extraction, table detection and mismatch warnings run.
- Clause chunks, Ready-only retrieval and validated extractive citations run.
- Chat/cache status and document removal invalidation run.
- React frontend builds and was locally served with CORS verification.

## What is incomplete

- Live Tesseract binary absent.
- Gemini key/live calls absent.
- PostgreSQL/pgvector runtime absent.
- Docker daemon not running.
- Public provider deployment absent.
- Citation original-page/open-image route absent.
- Frontend member management is not complete.
- Real fixture retrieval accuracy is not fully evaluated.

## Reproduction

Use `README.md` for local setup and `docker-compose.yml` for container topology.
Use `docs/ASSIGNMENT.md` and `docs/FIXTURE_INVENTORY.md` for source and fixture
mapping. Use `PROGRESS.md` for each milestone's exact commands and observations.
