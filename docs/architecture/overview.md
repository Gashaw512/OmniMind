# Architecture overview

OmniMind is a modular monolith. The API owns HTTP concerns; identity and tenancy own organization-level resources; core owns settings, database lifecycle, and rate limiting; knowledge owns document extraction and object storage. The current retrieval path is PostgreSQL full-text search. Assistant runtime, model gateway, generalized connectors, and SDKs are not implemented.

```mermaid
flowchart TB
  Client --> API[FastAPI /v1]
  API --> Identity[Identity and tenancy package]
  Identity --> DB[(PostgreSQL)]
  API --> Knowledge[Knowledge base and document API]
  Knowledge --> Store[Local development object store]
  Knowledge --> DB
  API --> Retrieval[PostgreSQL full-text search]
  Retrieval --> DB
  Sources -. planned .-> Connectors[Website, database, REST connectors]
  Connectors -. planned .-> Knowledge
  API -. planned .-> Assistant[Assistant and conversation APIs]
  Assistant -. planned .-> Retrieval
  API -. planned .-> Gateway[Provider-independent model gateway]
  Gateway -. planned .-> Assistant
```

Solid edges represent current implementation; dashed edges and nodes are planned. PostgreSQL is the source of truth for metadata, tenant scope, and search. Redis currently backs API request limiting. Document content uses a local filesystem adapter in development. Ingestion runs as an in-process FastAPI background task and is not durable across API restarts.

