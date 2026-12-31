# Product and ecosystem strategy

## Product direction

OmniMind is intended to be developer-first, API-first knowledge infrastructure that applications can embed without replacing their identity provider, business logic, or user interface. The initial product wedge is permission-aware knowledge access for existing applications. Today, only organization/workspace API-key scopes and PostgreSQL tenant isolation are enforced; trusted end-user, group, and document permissions remain planned. See [project status](status.md) for the implementation boundary.

The immediate engineering sequence is deployment verification, trusted host-authorization context, retrieval evaluation and pagination, then durable object storage and a first connector. Model-backed answers and assistants follow only after authorization can be tested before evidence reaches a caller or model.

## Ecosystem and repository

Keep the API, tenancy policy, schemas, migrations, tests, examples, and future SDKs in this monorepo while they share contracts and maintenance. Consider extraction only when a component has a stable API boundary, an independent release need, and maintainers able to own compatibility and security fixes. The [architecture decisions](../architecture/overview.md) document the current modular-monolith boundary.

## Open source and sustainability

The repository remains MIT-licensed. Tenant isolation, authorization correctness, and other essential safety controls belong in the open-source core. Potential paid work includes managed hosting, deployment assistance, integration services, support, and operational features, but OmniMind has no current cloud service, enterprise support operation, or SSO offering. Validate demand and operating cost before publishing a commercial plan. Do not introduce a CLA, license change, or commercial restriction without founder approval and legal review.

## Community focus

Prioritize a reproducible local install, a useful upload/search example, clear contribution tasks, and maintainers who respond consistently. Useful indicators are successful first searches, real application integrations, repeat external contributors, and issue triage time—not star counts alone. Draft contribution tasks are listed in the [issue backlog](../community/ISSUE_BACKLOG.md); they are not yet GitHub issues.

## Competitive position

The adjacent ecosystem includes RAG frameworks, visual AI application builders, self-hosted knowledge apps, vector databases, and managed Postgres platforms. OmniMind should not claim superior retrieval or broader capability. Its potential distinction is a stable API and tenancy-aware document lifecycle that an existing backend can integrate while retaining its application identity and UX. This remains a product hypothesis until demonstrated through working integrations. The detailed dated comparison and references are preserved in the [competitive-analysis source](https://github.com/Gashaw512/OmniMind/blob/master/docs/archive/strategy/COMPETITIVE_ANALYSIS.md).

## Ownership

The repository remains `Gashaw512/OmniMind`. A future organization transfer has not been approved or performed; no candidate organization or handle is claimed to be available. The [migration checklist](organization-migration.md) preserves the required transfer and post-transfer checks.

