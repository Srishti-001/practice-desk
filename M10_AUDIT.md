# M10 Final Audit

## Summary

This is a locally verified prototype, not a hosted production deployment.
The final automated suite has 45 passing tests and the frontend production
build succeeds.

## Implemented

- User signup, login, firms and expiring invitations.
- Firm and workspace assignment authorization.
- PDF/PNG/JPEG magic-byte validation and workspace SHA-256 deduplication.
- Queued/Processing/Ready/Failed status and persisted processing jobs.
- Retry/backoff, stale lease reclaim, transient failure injection and
  idempotent extraction/chunk writes.
- Native-text PyMuPDF extraction, pdfplumber table detection and JSON export.
- Invoice/credit field parsing, mismatch and review warnings.
- Tenant-scoped Ready chunk retrieval, chat history and exact no-answer.
- Gemini/extractive fallback and citation chunk-ID validation.
- Versioned bounded cache with HIT/MISS and compute time.
- React/TypeScript/Tailwind frontend with local API integration.
- HLD, LLD, README, implementation note and deployment files.

## Partially implemented or unverified

| Area | Gap |
|---|---|
| Tesseract/OCR | Python wrapper exists, but the Tesseract executable was unavailable locally. Scanned fixtures return review flags, not verified OCR text. |
| Real fixture extraction accuracy | Native page/table extraction was tested; scanned and handwritten accuracy, 173-row completeness and timber mismatch data were not independently verified. |
| PostgreSQL | Migration and queue SQL are authored, but PostgreSQL and `SKIP LOCKED` runtime were unavailable. |
| Embeddings/search | Search uses deterministic hash embeddings and Python lexical/RRF scoring, not PostgreSQL FTS or pgvector. |
| Gemini | REST integration exists, but no live API key or hosted response was verified. |
| Live deployment | No public URL, browser clean session or hosted migration/seed run exists. |
| Citations | Server-authorized original PDF/image endpoint exists; highlighted crop and frontend clickable jump/page viewer are incomplete. |
| Frontend admin | Invitation/assignment backend exists, but dedicated member-management UI is incomplete. |
| PostgreSQL storage | Shared/persistent upload storage must be provisioned in any real deployment. |

## Mandatory items not fully satisfied

- Live demo URL and public GitHub submission evidence.
- Real Tesseract/vision OCR across all scanned fixtures.
- PostgreSQL/pgvector/full-text production retrieval.
- Full original-citation page viewer with page-image highlight.
- Complete frontend member-management workflow.
- Hosted clean-browser demo scenario verification.

## Final test evidence

- Full pytest suite: `45 passed, 2 warnings`.
- Frontend build: `npm run build` succeeded.
- Python compileall: succeeded.
- Docker Compose configuration: resolved all four services.
- M8 migration cycle: upgrade/check/downgrade/re-upgrade succeeded on SQLite.
- Demo seed: 2 firms, 3 client workspaces and 4 users observed locally.
- No live deployment or PostgreSQL runtime is claimed.
