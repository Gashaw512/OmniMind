# How OmniMind connects

OmniMind is being built as open-source intelligence infrastructure for existing applications. Today, the API accepts application credentials, can verify an optional end-user identity, isolates organization and workspace data, processes uploaded documents, and searches indexed text. Fine-grained user authorization and model-backed intelligence are future work.

The longer-term direction is an open-source trust and intelligence layer between existing applications, identity systems, knowledge sources, and AI capabilities. That is a direction, not a description of a finished platform: the current release does not execute models, apply user-level document policy, or run agents.

The map below separates the working foundation from the intended direction. **Implemented** means present in the repository; verification boundaries are listed in each component. **Partial** means a related foundation exists, but the named capability is incomplete. **Planned** marks capabilities that do not work today.

## Architecture map

<div class="omni-architecture" data-omnimind-architecture>
  <div class="omni-map-scroll" tabindex="0" aria-label="Scrollable six-layer OmniMind architecture diagram">
    <svg class="omni-map" viewBox="0 0 1080 586" role="img" aria-labelledby="omni-map-title omni-map-description">
      <title id="omni-map-title">How OmniMind connects applications, identity, authorization, knowledge, intelligence, and governance</title>
      <desc id="omni-map-description">Six connected layers. Current capabilities are blue, partial capabilities are amber, and planned capabilities are grey. The current path is an existing application through an API key and tenant/workspace policy to document ingestion or PostgreSQL keyword search. End-user identity is verified but does not authorize documents. Models and agents are planned.</desc>
      <defs>
        <marker id="omni-arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8 Z" class="omni-arrow-head"/></marker>
      </defs>
      <g class="omni-lane-labels" aria-hidden="true">
        <text x="16" y="30">01 · APPLICATION</text>
        <text x="196" y="30">02 · IDENTITY &amp; TRUST</text>
        <text x="376" y="30">03 · AUTHORIZATION</text>
        <text x="556" y="30">04 · KNOWLEDGE</text>
        <text x="736" y="30">05 · INTELLIGENCE</text>
        <text x="916" y="30">06 · GOVERNANCE</text>
      </g>
      <g class="omni-flow-links" aria-hidden="true">
        <path data-link="app-key" d="M150 110 C172 110 174 110 194 110" marker-end="url(#omni-arrow)"/>
        <path data-link="key-policy" d="M330 110 C352 110 354 110 374 110" marker-end="url(#omni-arrow)"/>
        <path data-link="policy-knowledge" d="M510 110 C532 110 534 110 554 110" marker-end="url(#omni-arrow)"/>
        <path data-link="knowledge-app" d="M694 110 C716 110 718 110 734 110" marker-end="url(#omni-arrow)"/>
        <path data-link="trust-user" d="M260 170 C260 206 434 206 434 170" marker-end="url(#omni-arrow)"/>
        <path data-link="knowledge-governance" d="M624 170 C624 236 974 236 974 170" marker-end="url(#omni-arrow)"/>
        <path data-link="identity-governance" d="M260 170 C260 280 974 280 974 170" marker-end="url(#omni-arrow)"/>
      </g>
      <g class="omni-layer-boxes" aria-hidden="true">
        <rect x="8" y="44" width="164" height="520" rx="14"/>
        <rect x="188" y="44" width="164" height="520" rx="14"/>
        <rect x="368" y="44" width="164" height="520" rx="14"/>
        <rect x="548" y="44" width="164" height="520" rx="14"/>
        <rect x="728" y="44" width="164" height="520" rx="14"/>
        <rect x="908" y="44" width="164" height="520" rx="14"/>
      </g>
      <g class="omni-nodes">
        <g class="omni-node is-current" data-node="app" transform="translate(20 78)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Developer app</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-planned" data-node="sdk" transform="translate(20 158)"><rect width="140" height="64" rx="10"/><text x="12" y="25">SDKs · mobile</text><text x="12" y="46" class="node-status">Planned</text></g>
        <g class="omni-node is-current" data-node="api-key" transform="translate(200 78)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Application API key</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-current" data-node="user-identity" transform="translate(200 158)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Verified user</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-planned" data-node="delegation" transform="translate(200 238)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Workload · delegation</text><text x="12" y="46" class="node-status">Planned</text></g>
        <g class="omni-node is-current" data-node="tenant-policy" transform="translate(380 78)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Tenant / workspace</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-partial" data-node="user-policy" transform="translate(380 158)"><rect width="140" height="64" rx="10"/><text x="12" y="25">User permissions</text><text x="12" y="46" class="node-status">Not enforced</text></g>
        <g class="omni-node is-current" data-node="ingestion" transform="translate(560 78)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Upload · worker</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-current" data-node="keyword" transform="translate(560 158)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Keyword retrieval</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-planned" data-node="connectors" transform="translate(560 238)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Vector · connectors</text><text x="12" y="46" class="node-status">Planned</text></g>
        <g class="omni-node is-planned" data-node="models" transform="translate(740 78)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Model integration</text><text x="12" y="46" class="node-status">Planned</text></g>
        <g class="omni-node is-planned" data-node="agents" transform="translate(740 158)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Agents · tools</text><text x="12" y="46" class="node-status">Planned</text></g>
        <g class="omni-node is-current" data-node="audit" transform="translate(920 78)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Audit events</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-current" data-node="lifecycle" transform="translate(920 158)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Key · document lifecycle</text><text x="12" y="46" class="node-status">Implemented</text></g>
        <g class="omni-node is-planned" data-node="observability" transform="translate(920 238)"><rect width="140" height="64" rx="10"/><text x="12" y="25">Evaluation · telemetry</text><text x="12" y="46" class="node-status">Planned</text></g>
      </g>
      <text class="omni-map-note" x="20" y="338">CURRENT REQUEST PATH</text>
      <text class="omni-map-copy" x="20" y="365">The application sends an API key. Optional user identity is verified separately.</text>
      <text class="omni-map-copy" x="20" y="391">Tenant and workspace RLS constrain data before PostgreSQL returns keyword matches.</text>
      <text class="omni-map-copy" x="20" y="417">User-level document permissions are not enforced; both identities see the same key-scoped data.</text>
      <text class="omni-map-copy" x="20" y="467">MODEL BOUNDARY</text>
      <text class="omni-map-copy" x="20" y="493">OmniMind currently does not call a model. Any future model path must follow authorization.</text>
    </svg>
  </div>

  <div class="omni-legend" aria-label="Architecture status legend">
    <span><i class="legend-current"></i> Implemented</span>
    <span><i class="legend-partial"></i> Partial or incomplete</span>
    <span><i class="legend-planned"></i> Planned</span>
  </div>

  <section class="omni-player" aria-labelledby="omni-player-title">
    <div class="player-heading">
      <div>
        <p class="omni-eyebrow">INTERACTIVE WALKTHROUGH</p>
        <h2 id="omni-player-title">Follow a request</h2>
      </div>
      <label for="omni-flow-select">Scenario
        <select id="omni-flow-select">
          <option value="setup">Application and identity setup · Implemented</option>
          <option value="ingestion">Document ingestion · Implemented</option>
          <option value="retrieval">Authenticated knowledge retrieval · Partial</option>
          <option value="rejection">Forged identity rejection · Implemented</option>
          <option value="delegation">Delegated agent access · Planned</option>
          <option value="revocation">Permission revocation · Partial / planned</option>
        </select>
      </label>
    </div>
    <p id="omni-flow-summary" class="omni-flow-summary" aria-live="polite"></p>
    <p id="omni-flow-step" class="omni-flow-step" aria-live="polite"></p>
    <div class="omni-controls" role="group" aria-label="Walkthrough controls">
      <button type="button" id="omni-play">Play</button>
      <button type="button" id="omni-pause">Pause</button>
      <button type="button" id="omni-back">Back</button>
      <button type="button" id="omni-next">Next</button>
      <button type="button" id="omni-replay">Replay</button>
    </div>
    <p class="omni-player-note">The walkthrough is an explanatory diagram. It uses no credentials, tokens, live requests, or customer data.</p>
  </section>
</div>

## Flow status and security boundaries

The walkthrough distinguishes verified user identity from authorization. `Authorization: Bearer …` authenticates an OmniMind application key. `X-OmniMind-User-Token` optionally establishes a verified user identity for that request. Neither credential alone grants that user access to particular documents. The API rejects an invalid supplied user token; omitting the token retains the current key-only behavior.

PostgreSQL row-level security (RLS) enforces organization and optional workspace scope using the authenticated key context. This is a database-enforced tenant boundary, not document-level user authorization. A model cannot decide who may read a record: in a future model-backed path, authorization must filter data before retrieval results or constructed model context can contain it. A citation must never expand access beyond the evidence already authorized.

Delegation is a separate trust step. An application being authenticated does not give its agent the authority of the user who happens to use that application. OmniMind does not yet implement agent identity, delegated tokens, policy decisions for document grants, or authorized tool execution.

Connectors must preserve source-system authority where available. Indexed knowledge can become stale after source permission changes unless synchronization and authorization checks account for those changes. Reading knowledge and performing a business action are also different permissions: a future agent must not infer permission to change a CRM, HR, or financial record from permission to read related documentation.

## Component details

### 1. Application layer

??? note "Developer application and REST API · Implemented"

    An existing application backend calls the versioned API. The current public interface is REST; there are no published Python or TypeScript SDKs. Browser code must not receive organization-wide API keys.

    - **Configuration:** `OMNIMIND_BOOTSTRAP_API_KEY`, `OMNIMIND_API_KEY_PEPPER`, `OMNIMIND_DATABASE_URL`, `OMNIMIND_BOOTSTRAP_DATABASE_URL`, and `OMNIMIND_REDIS_URL`; see [development setup](../development/setup.md). Compose definitions are in [`docker-compose.yml`](https://github.com/Gashaw512/OmniMind/blob/master/docker-compose.yml).
    - **Ports:** the base Compose file publishes API port `8000`; the API docs are `/v1/docs` and readiness is `/v1/ready`. The development overlay binds PostgreSQL `5432` and Redis `6379` to loopback.
    - **Code:** [`apps/api/main.py`](https://github.com/Gashaw512/OmniMind/blob/master/apps/api/main.py), [`apps/api/routes.py`](https://github.com/Gashaw512/OmniMind/blob/master/apps/api/routes.py).
    - **Try it:** [first document search](../getting-started/quickstart.md) or the [API reference](../api/reference.md).
    - **Verify:** `docker compose up --build --wait -d`, then `curl -fsS http://localhost:8000/v1/ready`.

    **Planned:** SDKs and first-party mobile packages. See the [roadmap](../project/roadmap.md).

### 2. Identity and trust

??? note "Application keys and verified user identity · Implemented"

    Application keys are sent as bearer credentials. Optional user identity is a separate OIDC-compatible JWT in `X-OmniMind-User-Token`. Provider issuer, audience, JWKS URL, and client-to-application bindings are server configured. Linking users is an operator task; there is no auto-provisioning or public identity-management endpoint.

    - **Configuration:** `OMNIMIND_USER_IDENTITY_PROVIDERS`; `OMNIMIND_USER_IDENTITY_ALLOW_HTTP_IN_DEVELOPMENT` is accepted only with `OMNIMIND_ENVIRONMENT=development`. Example provider JSON and claim rules are in the [verified identity guide](../security/user-identity.md).
    - **Ports:** Keycloak demo uses host `127.0.0.1:8081`; the API is `127.0.0.1:8000` in the demo overlay. Both are loopback-bound for this local demo only.
    - **Code:** [`packages/identity/user_tokens.py`](https://github.com/Gashaw512/OmniMind/blob/master/packages/identity/user_tokens.py), [`scripts/manage_user_identity.py`](https://github.com/Gashaw512/OmniMind/blob/master/scripts/manage_user_identity.py).
    - **Example:** [identity demo](../guides/identity-demo.md), with fake users and no printed tokens.
    - **Verify:** `python examples/identity-demo/run.py up` (requires Docker Compose v2.24.4+); remove its resources with `python examples/identity-demo/run.py down`.

    **Planned:** workload identity and signed delegated authority. They are not configuration options or usable API capabilities today.

### 3. Authorization

??? note "Application scopes and tenant/workspace RLS · Implemented; user resource authorization planned"

    The API checks key scopes. PostgreSQL forced RLS constrains organization and optional workspace data. Membership records exist, but user membership does not currently filter document search or reads. There are no user/group document grants or policy decision engine.

    - **Configuration:** `OMNIMIND_DATABASE_URL`, `OMNIMIND_BOOTSTRAP_DATABASE_URL`, `OMNIMIND_MIGRATION_DATABASE_URL`, and `OMNIMIND_WORKER_DATABASE_URL` are server-side role URLs; local role bootstrap is [`infrastructure/docker/init-roles.sql`](https://github.com/Gashaw512/OmniMind/blob/master/infrastructure/docker/init-roles.sql).
    - **Ports:** PostgreSQL listens on `5432` in the Compose network; `docker-compose.dev.yml` publishes it only as `127.0.0.1:5432`.
    - **Code and policy:** [`packages/core/database.py`](https://github.com/Gashaw512/OmniMind/blob/master/packages/core/database.py), [`migrations/versions/0002_security_tenancy.py`](https://github.com/Gashaw512/OmniMind/blob/master/migrations/versions/0002_security_tenancy.py), [`migrations/versions/0003_knowledge_documents.py`](https://github.com/Gashaw512/OmniMind/blob/master/migrations/versions/0003_knowledge_documents.py).
    - **Verify:** prepare `omnimind_test` and run `pytest` as described in [testing](../development/testing.md). SQLite does not validate PostgreSQL RLS or database roles.

    **Planned:** user/group grants, role and attribute policy, explicit deny decisions, and immediate resource-permission revocation. Do not treat the current RLS boundary as user-level authorization.

### 4. Knowledge and integration

??? note "Document ingestion, durable worker, local object storage, and keyword search · Implemented"

    The API validates and stores supported uploads, writes the version and durable job to PostgreSQL, and returns `202`. The separate worker extracts text, chunks it, and writes chunks for the successful version. Search is PostgreSQL full-text keyword retrieval; there are no embeddings or vector index. Uploaded objects use a shared local filesystem volume, not S3.

    - **Configuration:** `OMNIMIND_STORAGE_PATH`, `OMNIMIND_MAX_UPLOAD_BYTES`, `OMNIMIND_INGESTION_MAX_ATTEMPTS`, `OMNIMIND_INGESTION_LEASE_SECONDS`, `OMNIMIND_INGESTION_POLL_INTERVAL_SECONDS`.
    - **Ports:** API `8000`; PostgreSQL `5432`; Redis rate limiting `6379`, all service-to-service on Compose networking. The dev overlay binds database and Redis host ports to loopback.
    - **Code:** [`packages/knowledge/ingestion.py`](https://github.com/Gashaw512/OmniMind/blob/master/packages/knowledge/ingestion.py), [`packages/knowledge/storage.py`](https://github.com/Gashaw512/OmniMind/blob/master/packages/knowledge/storage.py), [`apps/worker/main.py`](https://github.com/Gashaw512/OmniMind/blob/master/apps/worker/main.py).
    - **Examples:** [document guide](../guides/documents.md) and [quickstart](../getting-started/quickstart.md).
    - **Verify:** upload a Markdown file, poll `GET /v1/documents/{id}` for `completed`, then call `POST /v1/retrieval/search` using the quickstart.

    **Planned:** embeddings, vector/hybrid retrieval, website/database/REST connectors, and object-storage adapters. No connector or vector-search configuration is available yet.

### 5. Intelligence and execution

??? warning "Model execution, context construction, generated citations, agents, and tools · Planned"

    There is no model gateway, assistant/chat API, prompt/context builder, model-generated answer, citation validator, agent runtime, or tool execution in the current implementation. OmniMind currently returns keyword matches and their source metadata. A developer's application may independently call a model, but OmniMind does not perform that model call today.

    The intended direction is to retrieve only authorized evidence first, construct a bounded context, and then call a configured provider. A model must never make access-control decisions or receive content before authorization has been applied.

    - **Current model settings or ports:** none.
    - **Current implementation files or verification command:** none; this is planned work, not a callable feature.
    - **Track:** [project roadmap](../project/roadmap.md).

### 6. Governance

??? note "Audit events and credential/document lifecycle · Implemented; operational observability and evaluation planned"

    The database stores audit events for API-key and verified-identity operations. API keys can expire, be revoked, and be rotated; users can be disabled through the trusted identity command. Document versions and ingestion job state are retained. These controls do not provide per-user document permission revocation because document grants do not exist yet.

    - **Configuration:** Redis connection/rate limits use `OMNIMIND_REDIS_URL`, `OMNIMIND_RATE_LIMIT_REQUESTS`, and `OMNIMIND_RATE_LIMIT_WINDOW_SECONDS`.
    - **Ports:** Redis `6379` inside the Compose network; the development overlay binds host access to `127.0.0.1:6379`.
    - **Code:** [`packages/identity/api_keys.py`](https://github.com/Gashaw512/OmniMind/blob/master/packages/identity/api_keys.py), [`packages/identity/models.py`](https://github.com/Gashaw512/OmniMind/blob/master/packages/identity/models.py), and the audit-writing path in [`apps/api/routes.py`](https://github.com/Gashaw512/OmniMind/blob/master/apps/api/routes.py).
    - **Verify:** key lifecycle and identity auditing are covered by the [API and security tests](../development/testing.md); the [identity demo](../guides/identity-demo.md) checks accepted/rejected identity audit reason codes.

    **Planned:** authorization-decision audit records for document grants, permission-change propagation, metrics/traces, and retrieval evaluation. Existing identity audit events are not access decisions for document content.

## Further reading

- [Current project status](../project/status.md) and [roadmap](../project/roadmap.md)
- [Architecture overview](overview.md) and [module boundaries](modules.md)
- [Security model](../security/model.md) and [verified user identity](../security/user-identity.md)
- [Local identity demonstration](../guides/identity-demo.md)
