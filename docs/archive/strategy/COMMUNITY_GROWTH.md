# Community growth

Grow through developer success and useful contributions, not engagement campaigns. The current repository has a document-to-keyword-search quickstart and a sample policy file. It does not yet have a maintained application integration example or SDK. The next community milestone is a reproducible install and an example that demonstrates how an existing backend can call the API while retaining its own user authorization.

## Practical program

- Keep the quickstart runnable and time it on a clean environment; publish measured setup time, not a target as if it were achieved.
- Publish small examples that preserve the host application's authentication and database: a FastAPI integration first, then TypeScript after an SDK exists. Mark the host application's authorization responsibility clearly until trusted end-user context is implemented.
- Label scoped bugs and docs fixes as `good first issue`; label work that needs an active maintainer as `help wanted`.
- Welcome connector proposals with a template covering auth, rate limits, cursor/sync strategy, deletion, source permissions, tests, and secret handling.
- Hold a monthly public roadmap/discussion update only when there is actual progress to report.
- Recognize contributors in release notes and changelog entries; avoid collecting vanity metrics as a substitute for shipped work.

## Measures that indicate value

- Clean installs and successful first retrievals from the quickstart.
- External integrations used in real applications.
- Repeat contributors and merged changes from first-time contributors.
- Issue time-to-triage and time-to-first-maintainer-response.
- Connector adoption and sync success, once connectors exist.
- SDK downloads and active usage, once packages exist.
- Retrieval evaluation quality and evidence/citation correctness, once answer generation exists.
- Documentation issue rate and quickstart completion feedback.

GitHub stars can help discovery but are not the main health metric. Do not run star campaigns, fabricate usage, or count generated PRs as community growth.
