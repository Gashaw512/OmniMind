# Contributing

Thank you for your interest in OmniMind. Contributions should make organization-scoped knowledge ingestion and retrieval more reliable, secure, and practical to integrate into existing applications. We welcome code, documentation, testing, security, developer-experience, and community contributions. Not every useful contribution requires an application-code change.

We value clear communication, reproducible results, and maintainable solutions over the size of a contribution.

## How to contribute

Start with the [project status](docs/project/status.md), [roadmap](docs/project/roadmap.md), [governance](GOVERNANCE.md), [architecture overview](docs/architecture/overview.md), [development setup](docs/development/setup.md), and [testing guide](docs/development/testing.md). These describe current capabilities, technical boundaries, priorities, decisions, and supported development commands. Roadmap items are not available features.

The [contribution backlog](docs/community/ISSUE_BACKLOG.md) contains issue-ready drafts, not necessarily active GitHub issues. Check whether a draft is still relevant and approved before starting.

Ways to help include:

- Fix defects or implement focused, discussed enhancements.
- Improve security controls or add tests for security boundaries.
- Expand unit, API, PostgreSQL integration, or regression coverage.
- Improve installation, API, architecture, and integration documentation or examples.
- Improve local development tools, error messages, and contributor workflows.
- Help with issues and technical discussions where GitHub Discussions are enabled.

Before reporting a bug, search existing issues and discussions where available. Include the revision or version, deployment mode, expected and observed behavior, and reproducible steps. Sanitize logs and requests; do not include credentials, customer documents, or private tenant data. For feature proposals, explain the problem, intended benefit, desired behavior, and compatibility, operational, and security implications. A proposal is not a commitment to implement it.

Discuss substantial changes before implementation. Open an issue or, when enabled, a discussion before introducing a public API, changing tenant behavior in a migration, adding a significant dependency, changing deployment architecture or compatibility policy, or altering a security boundary. This follows [project governance](GOVERNANCE.md). Small, isolated fixes and documentation corrections can usually go directly to a pull request.

## Local development

The development environment uses Python 3.12 or later, Git, and Docker Compose v2. PostgreSQL and Redis are required for the integration suite. Start from the latest default branch, `master`, then create a topic branch. For example:

```text
feature/tenant-management
fix/tenant-isolation
docs/api-reference
community/contribution-guide
```

These are naming examples, not branches that must remain in the repository. Submit a pull request; do not push contribution work directly to `master` or another shared branch. GitHub branch-protection and ruleset settings are managed outside the repository and are not asserted here.

For a host-run API and test environment, copy and configure the example environment file, install the development dependencies, and start PostgreSQL and Redis:

```bash
cp .env.example .env
# Replace the placeholder passwords and random secret values in .env.
# If .venv already exists with an older Python, replace that generated environment first.
python3.12 -m venv .venv
. .venv/bin/activate
python --version  # Confirm the active environment uses Python 3.12 or later.
python -m pip install -e ".[dev]"
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis
```

On PowerShell, use `Copy-Item .env.example .env`, create the environment with `py -3.12 -m venv .venv`, then activate it with `.venv\Scripts\Activate.ps1`. Confirm `python --version` reports Python 3.12 or later. Keep `.env` private and do not print its values. The [development setup guide](docs/development/setup.md) covers host environment loading, migrations, API startup, and Windows details. Start the API with `uvicorn apps.api.main:app --reload` after configuring its environment and applying the appropriate migrations.

Run integration tests only against the dedicated `omnimind_test` database. Apply migrations using the migration role configured by `OMNIMIND_MIGRATION_DATABASE_URL`, and switch runtime, bootstrap, and worker URLs as shown in the [testing guide](docs/development/testing.md). Do not point test commands at a database containing data you need to keep.

## Engineering and database standards

Keep changes focused, readable, typed, and consistent with the existing FastAPI, Pydantic, SQLAlchemy, and PostgreSQL patterns. Handle errors explicitly at application boundaries. Consider API compatibility, query cost, job retries, and operational failure modes. Discuss breaking changes before implementing them. Add dependencies only when the technical benefit justifies their maintenance cost.

Schema changes require an Alembic migration. Never edit a migration that may already have been applied in a shared environment; add a new migration. Preserve existing data and tenant-owned foreign-key constraints, and validate upgrades and relevant downgrade behavior against PostgreSQL with the repository roles.

PostgreSQL is required to test database behavior. SQLite cannot validate PostgreSQL Row-Level Security, grants, security-definer functions, or PostgreSQL transaction behavior. Changes to tenant-owned data, authorization, API keys, database roles, or worker access need relevant PostgreSQL-backed integration and regression tests. Do not weaken a policy or permission boundary to make a test pass.

## Security expectations

OmniMind authenticates organization/workspace integrations with scoped API keys and can optionally verify an end-user token from server-configured identity-provider settings. It does not enforce end-user, group, or document-level ACLs, so applications must continue to enforce user permissions themselves. See the [verified identity guide](docs/security/user-identity.md).

Contributions must preserve host-application authorization, tenant isolation, PostgreSQL RLS, database-role restrictions, input validation, and secret handling. Never:

- Treat a client-supplied tenant ID or role as proof of authorization.
- Expose one organization’s or workspace’s data to another.
- Weaken authorization, RLS, database grants, or tenant-owned data constraints.
- Introduce hardcoded credentials or expose secrets in logs, examples, tests, or issues.
- Add unrestricted model-generated SQL. Model execution is not implemented in the current project.

Changes affecting authentication, authorization, database permissions, tenant boundaries, or future model/SQL execution require additional review and tests for the affected boundary, including cross-tenant denial where applicable. Report vulnerabilities privately using the process in [SECURITY.md](SECURITY.md); do not publish exploitable details in issues or discussions.

## Tests and pull requests

Add or update tests for changed behavior. Depending on the change, this includes unit, API, regression, migration, PostgreSQL integration, authorization, or tenant-isolation tests. Use actual database roles and policies for database security checks; mocks alone are insufficient. Follow the [testing guide](docs/development/testing.md) for environment-specific commands.

Run relevant project checks and include the exact commands and observed results in the pull request:

```bash
ruff format --check .
ruff check .
mypy apps packages
pytest
python -m pip check
```

Do not report a check as passing unless it was run successfully. If a check is blocked, say which one and why. For public behavior or setup changes, update the relevant documentation, API references, examples, and changelog where appropriate. Do not describe planned or incomplete functionality as available.

Use the repository’s [pull-request template](.github/PULL_REQUEST_TEMPLATE.md). Explain:

- The problem and the implementation.
- User-facing impact and compatibility implications.
- Operational and security considerations.
- Tests and checks performed, with exact results.
- Relevant documentation or changelog updates.

Keep pull requests focused and reference related issues where applicable. Maintainers may request revisions, a narrower scope, or additional validation, and may decline changes that conflict with project priorities or governance.

## Community and licensing

Communicate respectfully and professionally, keep reviews constructive and evidence-based, and follow the [Code of Conduct](CODE_OF_CONDUCT.md). Maintainers are responsible for protecting OmniMind’s architecture, security boundaries, technical direction, compatibility, code quality, and long-term maintainability. Contributions are welcome; acceptance and merging remain subject to maintainer review and [project governance](GOVERNANCE.md).

OmniMind is licensed under the [MIT License](LICENSE). Submit only material you have the right to contribute and preserve applicable notices. No CLA or DCO is currently required.
