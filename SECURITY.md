# Security policy

Do not report vulnerabilities in public issues. Until a private security contact is configured, use GitHub's private vulnerability reporting feature if enabled.

API keys are high-entropy, returned once, and stored only as keyed HMAC digests. Keep `OMNIMIND_API_KEY_PEPPER`, bootstrap credentials, and database role passwords in a secret manager. Do not enable SQL parameter logging for the authentication or RLS context statements. Runtime and migration database credentials must remain separate.

The PostgreSQL integration suite is the source of evidence for RLS behavior; SQLite results are not accepted as tenant-isolation verification. See [the tenancy security review](docs/security/TENANCY_SECURITY_REVIEW.md) for the implemented controls and outstanding deployment verification.

