# Product gap analysis

## Initial audience

The best first audience is **backend and platform engineers adding organization-specific knowledge to an existing multi-tenant SaaS or internal application**. They already have user-facing product flows and want a service API that handles ingestion and retrieval without replacing their identity system or frontend. AI engineers are a second audience: they need explicit evidence and provider choice, but may prefer assembling their own pipeline if OmniMind offers only basic keyword search. Startup founders benefit when the API and deployment experience are reliable, but “all developers” is too broad for the first wedge.

## Pain and current value

Teams repeatedly build upload handling, tenant boundaries, chunking, retrieval, credentials, and source display in each product. OmniMind centralizes an initial slice behind a tenant-aware REST API: versioned document storage, extraction, durable worker processing, and keyword search. It does not yet provide semantic retrieval, source synchronization, chat providers, or per-user document access rules.

## Why choose OmniMind today?

There is not yet enough implemented product to make a strong general recommendation over mature tools. The credible early reason to evaluate it is the combination of a direct API, PostgreSQL-enforced tenancy, self-hostable deployment direction, and evidence-returning search. That becomes a meaningful choice only when the full happy path is dependable and documented. The foundation alone is not a moat.

## Difference from adjacent tools

- **RAG frameworks** such as LangChain, LlamaIndex, and Haystack provide components and composition for developers to build their own application. They offer flexibility, but the application team still owns product-specific identity, tenant policy, operational APIs, and integration UX.
- **Visual AI application platforms** such as Dify and Flowise emphasize building apps/workflows through a UI and connecting models, tools, and sources. OmniMind should not imitate their canvas. Its wedge is a narrow backend infrastructure API that an existing product can call while retaining its own UX and identity.
- **Self-hosted AI applications** such as AnythingLLM and RAGFlow provide a more complete ready-to-use experience, including workspaces/datasets, document processing, retrieval, and chat. They are stronger choices when a team wants an application deployed quickly. OmniMind needs to win where the customer already has an application and wants an API/control boundary.
- **Vector/search databases** such as Qdrant, Weaviate, Chroma, and PostgreSQL/pgvector solve storage and retrieval primitives. They do not by themselves define OmniMind's organization onboarding, app credentials, source lifecycle, and HTTP integration contract. OmniMind must still avoid rebuilding a database: PostgreSQL should remain the first default until a measured need requires an adapter.
- **Managed database platforms** such as Supabase combine Postgres, auth, storage, and vector examples. Existing customers may already have most primitives there. OmniMind should integrate with their system and prove a valuable knowledge lifecycle, rather than claim that another Postgres API is inherently different.

## Initial product wedge

Build **permission-aware knowledge retrieval for existing applications**. Today OmniMind enforces API-key scopes and organization/workspace boundaries. The next missing boundary is a trusted way for an existing application's identity and authorization system to constrain a user's retrieval. A developer should be able to ingest documents, test queries, and eventually receive answers with citations without replacing the host identity provider. The trusted permission check must exist before adding model-backed responses.

The current versioned upload-plus-keyword-search slice is a useful first step, not the full wedge. The major gaps are trusted end-user authorization context, pagination/evaluation, production object storage, semantic/hybrid retrieval, assistants, and grounded-answer tests. Current API-key organization/workspace isolation must not be presented as user-level permission awareness.

## Adoption and retention

Repeat use comes from sources staying synchronized, predictable retrieval quality, stable assistant/chat APIs, traceable answers, simple SDKs, and clear operational controls. Recommendations come from a quick integration into an existing application, examples that preserve the application's own auth and database, and docs that work on the first try. Developers will leave if local setup is fragile, the API is underspecified, ingestion silently loses jobs, citations cannot be verified, tenant controls are hard to reason about, or the product requires replacing their stack.

## What not to build yet

- A general agent/workflow canvas or LangGraph dependency before a concrete stateful use case.
- A widget before safe end-user/session credentials and a proven chat API.
- Many connectors before the connector contract, sync semantics, secret handling, and source lifecycle are tested with one website and one database connector.
- Multiple vector databases, model marketplaces, or pricing tiers before retrieval and workload evidence.
- Frontend/dashboard work that makes the backend API dependent on React.
