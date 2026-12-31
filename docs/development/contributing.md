# Contributing to OmniMind

The root [contribution guide](https://github.com/Gashaw512/OmniMind/blob/master/CONTRIBUTING.md) defines the contributor workflow and code expectations. [Governance](https://github.com/Gashaw512/OmniMind/blob/master/GOVERNANCE.md) describes project decision-making. These policies are maintained in the repository root.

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

The script targets `Gashaw512/OmniMind` by default; set `GITHUB_REPOSITORY=owner/name` to target a fork. It creates or updates remote repository labels, so run it only when authorized to administer that repository.
