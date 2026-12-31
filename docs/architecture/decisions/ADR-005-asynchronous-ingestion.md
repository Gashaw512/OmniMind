# ADR-005: Asynchronous ingestion

- **Status:** Accepted
- **Decision:** document processing will run as retryable background jobs separated from HTTP request handling.
- **Reason:** extraction and embedding can exceed request budgets and need observable retries.
- **Consequences:** PostgreSQL is the durable job source of truth. A separately runnable worker claims jobs with a restricted `FOR UPDATE SKIP LOCKED` function and expiring leases. Upload metadata and jobs commit in one transaction, so queue publication has no separate failure window. Redis remains dedicated to request rate limiting.

