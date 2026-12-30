# Contributing to OmniMind

Read the root [contribution guide](../../CONTRIBUTING.md) and [governance](../../GOVERNANCE.md). The project is founder-led; large API, tenancy, license, and deployment changes should be discussed before implementation.

## Before opening a pull request

```bash
ruff format .
ruff check .
mypy apps packages
pytest
```

The PostgreSQL tests require the database roles and migrations described in [development setup](setup.md). Include the exact checks you ran in the PR. Add or update OpenAPI-visible Pydantic schemas and endpoint docs when changing the public API.

## Issue labels

Maintainers can provision the starter triage labels with GitHub CLI authentication:

```bash
make labels-sync
```

The script targets `Gashaw512/OmniMind` by default; set `GITHUB_REPOSITORY=owner/name` to target a fork. It creates or updates labels and changes remote repository metadata, so run it only when authorized to administer that repository. Label provisioning was not run as part of this code change.
