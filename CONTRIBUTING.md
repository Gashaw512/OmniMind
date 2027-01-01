# Contributing

OmniMind contributions should make organization-scoped knowledge ingestion and retrieval more useful, reliable, secure, and straightforward to integrate. Contributions are welcome from application and infrastructure developers, documentation contributors, testers, security researchers, and community participants.

## Start here

- [Project status](docs/project/status.md) describes what is implemented and what remains unverified.
- [Roadmap](docs/project/roadmap.md) and [governance](GOVERNANCE.md) explain priorities and how project decisions are made.
- [Development setup](docs/development/setup.md) and [testing](docs/development/testing.md) contain the detailed environment and test instructions.
- Review the [architecture](docs/architecture/overview.md), [security model](docs/security/model.md), [security reporting policy](SECURITY.md), and [Code of Conduct](CODE_OF_CONDUCT.md) before changes that affect those areas.
- The [contribution issue backlog](docs/community/ISSUE_BACKLOG.md) has scoped tasks and testing expectations. Confirm an issue is still relevant before starting.

Useful contributions include focused feature work and bug fixes, security improvements, PostgreSQL and regression tests, documentation and examples, development-tooling improvements, and constructive participation in issues and discussions where enabled. Check current status before proposing work; roadmap items are not implemented features.

## Discuss larger changes first

Open an issue or, when Discussions are enabled, a discussion before implementing a new public API, a migration that changes tenant behavior, a significant dependency, deployment-architecture changes, a security-boundary change, or a compatibility-policy change. This follows the decision process in [governance](GOVERNANCE.md) and helps avoid work that conflicts with the current product direction. Small, isolated fixes and documentation corrections can usually go directly to a pull request.

## Branch and pull-request workflow

The default branch is `master`. Start from its latest state, work on a topic branch, and submit a pull request. Do not push contribution work directly to `master` or another shared branch. Repository branch protection and ruleset settings are managed in GitHub and are not asserted here.

Use a short prefix that describes the change. For example:

```text
feature/tenant-management
fix/tenant-isolation
docs/api-reference
community/contribution-guide
```

These are naming examples, not branches that must remain in the repository. Keep each pull request focused and use the existing pull-request template. Explain the problem, the change, user impact, compatibility and operational implications, security considerations, checks performed, and documentation affected. Maintainers may request revisions, narrower scope, or additional validation, or decline changes that do not fit project direction.

## Local development

Use Python 3.12 or later, Git, and Docker Compose v2. Begin with the repository's local configuration and dependencies:

```bash
cp .env.example .env
# Replace the placeholder passwords and random secret values in .env.
python -m pip install -e ".[dev]"
docker compose up -d postgres redis
```

For PowerShell, use `Copy-Item .env.example .env`. Do not commit `.env` or print its values. The detailed [development setup](docs/development/setup.md) covers Windows environment loading, starting the API, and the PostgreSQL test environment.

Apply schema changes with Alembic using the migration principal configured by `OMNIMIND_MIGRATION_DATABASE_URL`. For the integration suite, target the dedicated `omnimind_test` database and switch the runtime, bootstrap, and worker URLs as described in [testing](docs/development/testing.md). Do not run integration tests against a database containing data you need to keep. To start the API locally after configuring its environment and applying the appropriate migrations:

```bash
uvicorn apps.api.main:app --reload
```

## Database, tenancy, and security

Schema changes require an Alembic migration. Do not edit a migration that may already have been applied in another environment; add a new migration instead. Preserve tenant-owned foreign-key relationships, database constraints, transaction-local tenant context, RLS policies, and database-role separation. Validate migrations against PostgreSQL using the repository roles and the intended test database.

SQLite cannot validate PostgreSQL RLS policies, role grants, security-definer functions, or PostgreSQL-specific transaction behavior. Changes involving tenant-owned data, authorization, migrations, API keys, or worker access need relevant PostgreSQL integration and regression tests. Do not weaken a security boundary to make a test pass.

The host application remains responsible for authenticating its end users and enforcing their permissions: OmniMind currently authenticates organization/workspace integrations with scoped API keys and does not enforce user, group, or document-level ACLs. Never:

- Treat a client-supplied tenant ID or role as proof of authorization.
- Expose data across organization or workspace boundaries.
- Allow unrestricted model-generated SQL. There is no model execution in the current implementation.
- Add hardcoded credentials, log secrets, or expose private documents in tests, examples, or issues.
- Bypass input validation, database permissions, or existing authorization checks.

Security-sensitive changes require a clear threat/permission explanation and tests for the affected boundary, including cross-tenant denial where applicable. Report vulnerabilities using the process in [SECURITY.md](SECURITY.md), not a public issue. Do not invent or publish a separate contact channel.

## Tests and quality

Add or update unit tests for local behavior and integration tests for database-backed behavior. For changes to tenant access, add PostgreSQL-backed isolation and authorization tests; for schema changes, test the migration path and relevant constraints. Include regression coverage for bugs and run the relevant existing CI checks where possible:

```bash
ruff format --check .
ruff check .
mypy apps packages
pytest
python -m pip check
```

Report exact commands and the results you observed. Do not mark a check as passing if it was not run; state which checks were blocked and why. For changes that affect the public API or user-facing setup, update the API/developer documentation and changelog where appropriate. Never document planned or incomplete functionality as available.

Keep changes readable, typed, and focused. Follow the existing Pydantic and SQLAlchemy conventions, return structured errors at API boundaries, and consider compatibility, query cost, background-job behavior, and operational failure modes. Add dependencies only when the change has a clear maintenance and technical justification.

## Licensing and conduct

OmniMind is licensed under the [MIT License](LICENSE). Submit only work you have the right to contribute and preserve applicable notices. No CLA or DCO is currently required. Participate respectfully and follow the [Code of Conduct](CODE_OF_CONDUCT.md); reviews should address the work constructively.

Maintainers are responsible for project architecture, security boundaries, technical direction, compatibility, and long-term maintainability. Contributions are welcome, but acceptance and merging remain subject to review and the decision process in [GOVERNANCE.md](GOVERNANCE.md).
