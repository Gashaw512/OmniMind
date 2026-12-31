# Architecture overview

OmniMind is a modular monolith with separately runnable API and ingestion-worker processes. The API owns HTTP concerns; identity and tenancy own organization-level resources; core owns settings, database lifecycle, and rate limiting; knowledge owns document extraction and object storage. PostgreSQL stores the job queue and document-version state. The current retrieval path is PostgreSQL full-text search. Assistant runtime, model gateway, generalized connectors, and SDKs are not implemented.

```mermaid
flowchart TB
  Client --> API[FastAPI /v1]
  API --> Identity[Identity and tenancy package]
  Identity --> DB[(PostgreSQL)]
  API --> Knowledge[Knowledge base and document API]
  Knowledge --> Store[Local development object store]
  Knowledge --> DB
  Knowledge -->|atomic version and job insert| DB
  Worker[Ingestion worker] -->|lease and tenant context| DB
  Worker -->|read original| Store
  Worker -->|extract and chunk| DB
  API --> Retrieval[PostgreSQL full-text search]
  Retrieval --> DB
  Sources -. planned .-> Connectors[Website, database, REST connectors]
  Connectors -. planned .-> Knowledge
  API -. planned .-> Assistant[Assistant and conversation APIs]
  Assistant -. planned .-> Retrieval
  API -. planned .-> Gateway[Provider-independent model gateway]
  Gateway -. planned .-> Assistant
```

Solid edges represent current implementation; dashed edges and nodes are planned. PostgreSQL is the source of truth for metadata, tenant scope, search, and ingestion jobs. Redis backs API request limiting. Document content uses a local filesystem adapter in development; Docker Compose mounts the same persistent volume into the API and worker.

