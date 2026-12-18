# ER Diagram

```mermaid
erDiagram
  USERS ||--o{ MEMBERSHIPS : has
  FIRMS ||--o{ MEMBERSHIPS : contains
  FIRMS ||--o{ FIRM_INVITATIONS : creates
  FIRMS ||--o{ CLIENT_WORKSPACES : owns
  USERS ||--o{ WORKSPACE_ASSIGNMENTS : assigned
  CLIENT_WORKSPACES ||--o{ WORKSPACE_ASSIGNMENTS : grants
  CLIENT_WORKSPACES ||--o{ DOCUMENTS : contains
  DOCUMENTS ||--o| EXTRACTIONS : has
  DOCUMENTS ||--o{ DOCUMENT_CHUNKS : indexed_as
  DOCUMENTS ||--o| PROCESSING_JOBS : processed_by
  USERS ||--o{ CHAT_MESSAGES : writes
  CLIENT_WORKSPACES ||--o{ CHAT_MESSAGES : stores

  USERS {
    uuid id PK
    string email UK
    string password_hash
  }
  FIRMS {
    uuid id PK
    string name
  }
  MEMBERSHIPS {
    uuid firm_id PK
    uuid user_id PK
    enum role
  }
  CLIENT_WORKSPACES {
    uuid firm_id
    uuid id PK
    string name
    int index_version
  }
  DOCUMENTS {
    uuid firm_id
    uuid client_id
    uuid id PK
    string sha256
    enum status
  }
  DOCUMENT_CHUNKS {
    uuid firm_id
    uuid client_id
    uuid document_id
    int chunk_index
    boolean indexed
  }
  PROCESSING_JOBS {
    uuid firm_id
    uuid client_id
    uuid document_id
    enum status
    int attempt_count
  }
```
