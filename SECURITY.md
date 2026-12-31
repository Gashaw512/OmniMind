# Security policy

Do not report vulnerabilities in public issues. Use [GitHub private vulnerability reporting](https://github.com/Gashaw512/OmniMind/security/advisories/new) if enabled. If it is unavailable, contact the repository owner privately through GitHub and request a secure channel before sharing technical details. Maintainers should enable private vulnerability reporting in repository settings before inviting broad security review.

API keys are high-entropy, returned once, and stored only as keyed HMAC digests. Keep `OMNIMIND_API_KEY_PEPPER`, bootstrap credentials, and database role passwords in a secret manager. Do not enable SQL parameter logging for the authentication or RLS context statements. Runtime and migration database credentials must remain separate.

The PostgreSQL integration suite is the source of evidence for RLS behavior; SQLite results are not accepted as tenant-isolation verification. See the [security model](docs/security/model.md), [tenancy security review](docs/security/tenancy-review.md), and [project status](docs/project/status.md) for implemented controls and unverified deployment details.

