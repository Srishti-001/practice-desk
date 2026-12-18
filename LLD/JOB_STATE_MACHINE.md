# Job State Machine

## States

```mermaid
stateDiagram-v2
  [*] --> Queued
  Queued --> Processing: claim + lease
  Processing --> Queued: retry/backoff
  Processing --> Succeeded: extraction + indexing commit
  Processing --> Failed: max attempts reached
  Processing --> Queued: lease timeout/reclaim
  Failed --> [*]
  Succeeded --> [*]
```

Document states mirror `Queued`, `Processing`, `Ready` and `Failed`.

## Retry rules

- Maximum attempts: `JOB_MAX_ATTEMPTS`, default 3.
- Backoff: `JOB_BACKOFF_SECONDS * 2^(attempt-1)`.
- `failure_stage`: `extraction` or `indexing`.
- Error text is an error category/type, not document text or PII.
- Lease timeout: `JOB_LEASE_SECONDS`, default 300 seconds.
- Stale Processing jobs return to Queued with reclaim state recorded.
- Transient demo failures: `TRANSIENT_FAIL_FIRST_ATTEMPTS`.

## Fairness

The PostgreSQL claim uses `FOR UPDATE SKIP LOCKED`. Worker logic also selects
eligible firms round-robin and applies `PER_FIRM_OCR_SLOTS`, default 1.
