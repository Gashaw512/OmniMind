# ADR-005: Asynchronous ingestion

- **Status:** Proposed
- **Decision:** document processing will run as retryable background jobs separated from HTTP request handling.
- **Reason:** extraction and embedding can exceed request budgets and need observable retries.
- **Consequences:** the worker technology and job idempotency contract will be selected with the ingestion milestone; Redis is present locally but unused today.

