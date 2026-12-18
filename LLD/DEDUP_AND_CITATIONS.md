# Deduplication and Citation Mapping

## Deduplication

SHA-256 is computed on uploaded bytes. Uniqueness is scoped to
`(firm_id, client_id, sha256)`.

- Same bytes in the same workspace: return existing document and `duplicate=true`.
- Different bytes under the same filename: create a new document.
- Same bytes in a different firm/client: create a separate record.
- The original filename is metadata, never identity.
- Stage writes delete/reinsert extraction/chunks per document or upsert by
  document/chunk location, preventing retry duplicates.

## Citation mapping

Each chunk stores:

- document ID
- page start/end
- parent section
- bounded text
- neighboring chunk IDs
- bbox and text anchor when available

Answer citations expose document ID, 1-based page and highlighted/source passage.
The server validates Gemini or model chunk IDs against the retrieved evidence
set. Unsupported answers must use exactly
`Not found in the indexed documents.` and citations remain empty.
