# OmniMind documentation

OmniMind is an open-source, API-first knowledge service for existing applications. The current release foundation supports organization/workspace-scoped document ingestion, durable background processing, and PostgreSQL keyword search.

## Start here

- [Install the local stack](getting-started/installation.md)
- [Upload a document and search it](getting-started/quickstart.md)
- [Explore the API](api/reference.md)

## What is implemented

The API uses scoped API keys and PostgreSQL row-level security for organization and optional workspace boundaries. A separate worker processes immutable document versions from durable PostgreSQL jobs. Search returns matching chunks and source metadata.

OmniMind can verify an optional OIDC-compatible end-user token alongside an application API key. This establishes identity only: user, group, and document permissions are not yet enforced. Semantic retrieval, model-backed answers, connectors, SDKs, and agent execution are also not implemented. See [project status](project/status.md) for verification details and the [roadmap](project/roadmap.md) for intended work.

## Technical reference

- [How OmniMind connects](architecture/connects.md) — current architecture, status, and interactive request flows
- [Architecture and data flow](architecture/overview.md)
- [Security model and limits](security/model.md)
- [Development and testing](development/setup.md)
- [Contributing](development/contributing.md)
- [Project strategy](project/strategy.md)

