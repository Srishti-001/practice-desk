# Implementation Note

## Extraction decisions

Native PyMuPDF text is used first. If a page has fewer than 40 characters,
Tesseract `image_to_data` is considered. OCR is also possible for standalone
images. OCR confidence is preserved at word level and values below 70 are
review flags. No text is filled as fact when OCR or the text layer is missing.

pdfplumber detects dense tables and records headers/rows/bbox. Invoice fields
are parsed generically from text and table columns. Missing values remain
missing; negative credit values remain negative. The reported total is kept
separate from the row sum and mismatch is warned.

## Search decisions

Chunks preserve page range and parent heading. They include neighbor IDs for
surrounding context. Retrieval joins only indexed chunks whose documents are Ready and scoped by
firm/client. `EMBEDDING_PROVIDER` selects local FastEmbed all-MiniLM-L6-v2 or
hosted Gemini `gemini-embedding-2`. Lexical scores and compatible cosine
similarities are fused with RRF. Chunk vectors store provider and model IDs;
changing either causes the authorized extraction route to rebuild stale chunk
embeddings. Search-cache keys include both settings.

If query or document embeddings are unavailable, chunks remain indexed
without vectors and retrieval uses positive keyword scores only. The API
returns `retrieval_mode=keyword_only`; the frontend labels the degraded mode.
`WORKER_IN_API_PROCESS=true` runs the worker in the API lifespan thread so
index and query embeddings share one lazy model instance. Docker images bake
the default local model into `/opt/fastembed`.

Gemini receives only top-k evidence and sees document text inside explicit
untrusted-data delimiters. Valid returned chunk IDs are checked against the
retrieved set. If Gemini is absent, slow or failed, the extractive fallback
returns supported ranked passages. Unsupported evidence produces the exact
no-answer sentence.

## Failure decisions

Uploads acknowledge quickly; processing is outside the API request. Jobs have
bounded attempts, stage, backoff and leases. Corrupt files fail only their own
job. Extraction and chunks are deleted/reinserted transactionally for retries.
Ready visibility occurs after the indexing transaction. In-process worker
shutdown requests stop polling and waits up to ten seconds for graceful exit;
any longer in-flight job is recovered after its lease expires.
