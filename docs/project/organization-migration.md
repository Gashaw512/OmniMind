# GitHub organization migration checklist

**Status:** planning only. No organization, transfer, rename, repository creation, or remote change has been performed. The candidate `OmniMind` organization handle is not asserted to exist or be available.

## Recommended path

Prefer transferring the existing repository after an official organization has been created and the founder approves the move. A transfer preserves the repository rather than starting a new history. GitHub says repository transfers carry issues, pull requests, releases, projects, settings, Git history, and redirects; organization defaults apply under the new owner, so verify effective access and settings after transfer. See [GitHub's repository transfer guide](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository).

Do not create a new repo at the old location after transfer: GitHub warns that doing so removes redirects from the old path. Do not rename or transfer during this preparation task.

## Before transfer

- [ ] Founder confirms the organization name, owner(s), recovery process, and legal/brand authority. Check actual handle availability in GitHub; do not infer it from this document.
- [ ] Create the organization through GitHub UI and configure at least two trusted owners, 2FA policy, member base permissions, repository creation/transfer policy, and billing/plan features.
- [ ] Confirm the founder has repository admin access and permission to create repositories in the target organization. Confirm no same-name repository or conflicting fork exists.
- [ ] Agree repository name, visibility, default branch, maintainer roles, issue triage, security contacts, and contribution governance.
- [ ] Review repository transfer effects and plan: Actions permissions/secrets/environments, branch protection/rulesets, webhook integrations, deploy keys, Apps/OAuth integrations, Pages/domains, packages, labels, Discussions, and security reporting. Validate which settings remain effective under organization policy.
- [ ] Create a backup of the Git repository and record the current commit/tag state. Export or inventory project settings that are not represented in Git.
- [ ] Announce a short freeze window for releases and disruptive repository settings changes.

## References that should change after transfer

Update and verify each item once the actual destination URL has been confirmed:

| Current reference | Follow-up |
| --- | --- |
| `README.md` CI badge and Actions link | Point to the transferred repository and confirm the badge workflow name |
| `.github/ISSUE_TEMPLATE/config.yml` Discussions and security links | Update to destination and verify Discussions/private reporting are enabled |
| `SECURITY.md` private reporting URL | Update and test the destination path; publish an alternative contact if disabled |
| `docs/development/setup.md` clone URL | Replace with destination HTTPS/SSH clone command |
| `docs/development/contributing.md` label-sync default | Set `GITHUB_REPOSITORY` or update the script default after transfer |
| `scripts/sync_github_labels.py` fallback repository | Update after the new owner/repo is confirmed |
| `docs/project/status.md` repository URL | Refresh the status page date and repository identity |
| Community links in `docs/project/strategy.md` and this checklist | Update only after the destination and GitHub features are confirmed |

The [archived community-readiness assessment](https://github.com/Gashaw512/OmniMind/blob/master/docs/archive/project-assessment/COMMUNITY_READINESS.md) records repository state at its assessment date. Preserve that historical context; do not rewrite it as if the current URL had always been official.

No personal author/copyright attribution should be replaced by an organization name merely because ownership changes. Preserve the MIT license, commit history, and contributor attribution.

## Transfer and post-transfer checks

- [ ] Use the repository Settings → Danger Zone → Transfer flow as an authorized owner/admin; select the actual organization and repository name, then review the confirmation.
- [ ] Confirm the original owner remains a collaborator with the intended role and add maintainer teams explicitly.
- [ ] Verify clone/fetch/push redirect and update local clone remotes only after the transfer. This assistant must not change remotes without explicit authorization.
- [ ] Confirm Actions, secrets, environments, rulesets/branch protection, issue forms, labels, Discussions, private vulnerability reporting, webhooks, deploy keys, Pages, packages, and integrations.
- [ ] Run CI, security scanning, and a release dry-run/build from the new location before announcing the move.
- [ ] Update README links, package metadata/homepage URLs, documentation, badges, labels script default, and any registry metadata. Do not create a second repository at the old path.
- [ ] Publish a short migration notice and keep the old redirect intact.
