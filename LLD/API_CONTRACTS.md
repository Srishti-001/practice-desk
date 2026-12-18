# API Contracts

All protected routes require `Authorization: Bearer <token>`.

## Authentication

### `POST /auth/signup`

Request:

```json
{
  "email": "owner@example.com",
  "password": "a-long-test-password",
  "display_name": "Owner",
  "firm_name": "Example Accounting"
}
```

Response: `201` with access token, user and owned firms.

An existing firm requires an invitation token. Signup without an invitation
always creates a new firm and owner membership.

### `POST /auth/login`

Request:

```json
{"email":"owner@example.com","password":"a-long-test-password"}
```

Response: `200` token response with all authorized firms.

## Workspace

- `GET /firms`
- `GET /firms/{firm_id}/clients`
- `POST /firms/{firm_id}/clients`
- `GET /firms/{firm_id}/clients/{client_id}`
- `POST /firms/{firm_id}/invitations`
- `POST /firms/{firm_id}/clients/{client_id}/assignments`
- `DELETE /firms/{firm_id}/clients/{client_id}/assignments/{user_id}`

Owner/admin only: workspace creation, invitations and assignments.
Accountants require an explicit workspace assignment.
Client roles require assignment to their own workspace.

## Upload

`POST /firms/{firm_id}/clients/{client_id}/documents`

Multipart field: `files` repeated.

Response: `202`

```json
{
  "documents": [
    {
      "id": "uuid",
      "original_filename": "invoice.pdf",
      "sha256": "64-character-sha256",
      "content_type": "application/pdf",
      "size_bytes": 49995,
      "page_count": 2,
      "status": "Queued",
      "failure_stage": null,
      "error_message": null,
      "created_at": "ISO-8601",
      "duplicate": false
    }
  ]
}
```

Validation errors:

- `415` unsupported magic type
- `422` empty/corrupt/oversize page-count violation
- `413` file exceeds byte limit
- `409` client PDF limit reached

## Status and extraction

- `GET /firms/{firm_id}/clients/{client_id}/documents`
- `GET /firms/{firm_id}/clients/{client_id}/documents/{document_id}`
- `GET /firms/{firm_id}/clients/{client_id}/documents/{document_id}/job`
- `POST /firms/{firm_id}/clients/{client_id}/documents/{document_id}/extract`
- `GET /.../extraction`
- `GET /.../extraction.json`

## Chat

`POST /firms/{firm_id}/clients/{client_id}/chat`

```json
{"query":"What is the claim deadline?","document_id":null,"top_k":5}
```

Response:

```json
{
  "answer": "Not found in the indexed documents.",
  "citations": [],
  "mode": "extractive",
  "fallback": false,
  "conflict": null,
  "cache": "MISS",
  "compute_time_ms": 1.25
}
```

No supported evidence may be cited unless its chunk belongs to the retrieved
Ready set in the authorized firm/client.
