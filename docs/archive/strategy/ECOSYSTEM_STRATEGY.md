# OmniMind ecosystem strategy

## Direction

Keep one repository while the central API, tenancy policy, schemas, and migrations are maintained together. Treat these as product areas, not separate projects or repositories:

| Area | Long-term responsibility | Current state |
| --- | --- | --- |
| **OmniMind Core** | API, identity, tenancy, knowledge lifecycle, retrieval, model gateway, grounded responses | API identity/tenancy, durable document processing, and keyword retrieval exist; model and assistant runtime do not |
| **OmniMind Connectors** | Document stores, websites, databases, REST APIs, and enterprise systems | No connector framework or connector implementation yet |
| **OmniMind SDKs** | Typed language clients over stable public APIs | No SDK package exists; the desired `omnimind` and `@omnimind/sdk` names have not been checked for registry availability |
| **OmniMind Examples** | Small integrations and reference applications | The quickstart and sample policy demonstrate document upload and keyword search; no maintained host-application integration example exists yet |
| **OmniMind Community** | Proposals, issue triage, contribution, maintainer coordination | Repository templates/docs are present; GitHub Discussions and remote labels/settings remain unverified |

## Recommended monorepo shape

Add real code only when a vertical slice needs it. Future homes can be `sdks/python`, `sdks/typescript`, `integrations/`, and `examples/`; no empty directories should be added in advance. Shared HTTP contracts and tenant/security tests remain in the core repository.

## When to extract a component

Consider a separate repository only when all of these are true:

1. It has a stable contract against OmniMind API versions.
2. It can release and test independently.
3. It has a maintainer/community able to own issues and security fixes.
4. Separate dependency management or distribution materially helps users.
5. The release and compatibility overhead is lower than keeping it here.

A connector with one maintainer and a small dependency set should usually remain in the monorepo. SDKs may later justify independent package releases while staying in this repository.

## Identity migration

The current repository URL is a deployment detail, not a reason to fork or recreate the project. If an official organization is established and the founder chooses to transfer ownership, follow the [current organization migration checklist](../../project/organization-migration.md). Do not use an unverified organization name, domain, or package namespace in public claims.
