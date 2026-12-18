# Low-Level Data Model

## Tables

| Table | Purpose |
|---|---|
| `users` | Identity and password hash |
| `firms` | Tenant |
| `memberships` | User role in firm |
| `firm_invitations` | Expiring, hashed-token firm invite |
| `client_workspaces` | Firm client plus index version |
| `workspace_assignments` | Accountant/client access to a workspace |
| `documents` | Original metadata, SHA-256 and status |
| `extractions` | Persisted page/table/field JSON |
| `document_chunks` | Indexed clause/page chunks and neighbors |
| `processing_jobs` | Queue state, attempts, lease and retry fields |
| `chat_messages` | Per-firm/client chat history and citations |

## Critical isolation keys

- `memberships`: `(firm_id, user_id)`
- `client_workspaces`: `(firm_id, id)`
- `workspace_assignments`: `(firm_id, client_id, user_id)`
- `documents`: `(firm_id, client_id, id)` and unique `(firm_id, client_id, sha256)`
- `extractions`: `(firm_id, client_id, document_id)`
- `document_chunks`: `(firm_id, client_id, document_id, chunk_index)`
- `processing_jobs`: `(firm_id, client_id, document_id)`
- `chat_messages`: `(firm_id, client_id)`

Composite tenant foreign keys prevent extraction/chunk/job/chat rows from
crossing workspace boundaries.
