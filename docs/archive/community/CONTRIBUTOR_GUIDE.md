# Contributor guide

Welcome. Start with a small, observable improvement and use the existing architecture. The project is a modular monolith; do not create a new service, package, or repository for a planned capability without a demonstrated need.

## Find useful work

Read the [current roadmap](../../project/roadmap.md), then look for issues tagged `good first issue`, `help wanted`, or `documentation` after maintainers seed those labels. There are no issue labels guaranteed until the label sync script has been run by a repository administrator. If no issue fits, use the feature request form to describe the user problem before making a large change.

Good early contributions include:

- Reproducible PDF/DOCX extraction fixtures and malformed-file tests.
- Improvements to first-run setup and API error examples.
- Tenant-isolation tests for knowledge APIs.
- Documentation fixes tied to behavior in the code.
- Small source connector proposals that include authentication, permissions, incremental sync, deletion, rate limits, and secret handling.

See the [issue-ready backlog](../../community/ISSUE_BACKLOG.md) for scoped starter contributions and larger engineering proposals.

## Set up and verify

Follow [development setup](../../development/setup.md). The short workflow is:

```bash
python -m pip install -e ".[dev]"
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis
ruff format .
ruff check .
mypy apps packages
pytest
```

PostgreSQL integration tests require the configured roles and migrations. SQLite does not test RLS. Include exact commands and observed results in a pull request; call out Docker/Redis checks you could not run.

## Branches and pull requests

Fork the current repository, create a focused branch from its default branch (`master` at the time of this guide), and open a PR against that repository. Explain the behavior, public API or migration effect, security impact, tests, and documentation updates. Do not push directly to the upstream repository unless a maintainer has granted that access.

Database changes need a new Alembic migration; do not edit applied migration files. Tenant-owned behavior needs PostgreSQL tests. Public API behavior needs Pydantic schemas and endpoint documentation. Avoid unrelated formatting or generated files in a feature PR.

## Feature and integration proposals

For a new connector, start with an issue and state whether it is live structured retrieval or indexed knowledge. Include source-side identity and permissions, secret management, pagination/change tracking, deletions, timeouts, and a safe local test approach. Never place credentials in source configuration returned to the model or in logs.

For provider and assistant work, preserve the public API's provider independence and ensure authorization precedes model context construction. Every returned citation must map to evidence actually retrieved for that request.

## Docs and security

Documentation changes are welcome; use short examples and verify route names against OpenAPI and code. For a suspected vulnerability, follow [SECURITY.md](../../../SECURITY.md) and do not create a public issue. Follow the [code of conduct](../../../CODE_OF_CONDUCT.md) in issues, discussions, reviews, and PRs.
