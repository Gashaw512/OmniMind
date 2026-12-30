# Community readiness

## Current baseline

The repository has a permissive MIT license, a root contribution guide, a security policy, a changelog, one CI workflow, and basic development/test docs. It did not have a code of conduct, support path, governance expectations, issue forms, PR template, discussion forms, dependency/code scanning workflow, or tag release workflow. The README previously linked a guessed `omnimind/omnimind` badge path despite the founder-provided repository being `Gashaw512/OmniMind`; the badge now points to the stated repository.

The local tree also contains `.github/modernize/.runtime/agent-hooks` scripts that invoke an external telemetry sender and a `telemetrySender.path` containing an absolute path into one developer's VS Code extension installation. They are not referenced by the checked-in GitHub workflows, are machine-specific, and are unrelated to OmniMind's product. I did not run them or remove them; their provenance and purpose should be reviewed by the founder before the next public release.

## What was added

- Code of conduct with a private reporting path that still needs a published maintainer contact.
- `SUPPORT.md`, `GOVERNANCE.md`, and more explicit contributing/security guidance.
- Bug, feature, docs, and connector issue forms; PR template; ideas, show-and-tell, and question discussion forms.
- CI, scheduled/on-change security scanning, and tag-based artifact/release workflows.
- A label sync script for `good first issue`, `help wanted`, docs, connector, bug, triage, and security labels.

These files do not prove that GitHub Discussions, private vulnerability reporting, Actions secrets/permissions, branch protection, remote labels, or releases have been configured. The remote repository was not accessible to the browser tool during this assessment, and no remote settings were changed.

## Readiness gaps

- CI has not been observed on GitHub Actions or against the pinned Compose PostgreSQL/Redis stack.
- A security workflow has been defined but its first CodeQL/pip-audit run is unverified.
- The tag workflow can package and create a GitHub release, but no release tag exists in the inspected checkout and the workflow has not been run.
- Label seed script has not been run against GitHub.
- Discussion forms only appear after Discussions are enabled in repository settings.
- There is no maintainer roster or CODEOWNERS file; governance therefore describes the current founder-led state without inventing extra maintainers.
- No contributor license agreement or license change was added. Preserve MIT and obtain legal review before adding a CLA, trademark restrictions, or a commercial license.
