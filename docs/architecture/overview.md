# Architecture overview

OmniMind starts as a modular monolith. The API owns HTTP concerns; identity and tenancy own organization-level resources; core owns settings and database lifecycle. Internal interfaces will isolate ingestion, retrieval, intelligence, and provider adapters when those capabilities are added.

```mermaid
flowchart TB
  Client --> API[FastAPI /v1]
  API --> Identity[Identity and tenancy package]
  Identity --> DB[(PostgreSQL)]
  API -. future .-> Retrieval[Retrieval interface]
  Retrieval -. future .-> Gateway[Provider-independent model gateway]
```

The current implementation includes only the identity and workspace vertical slice. PostgreSQL is the intended source of truth; Redis, object storage, workers, and model providers are future implementation milestones.

