# Security policy

Do not report security vulnerabilities in public issues. Until a private security contact is configured, contact the repository maintainers through GitHub's private vulnerability reporting feature if enabled.

The current milestone uses a server-side bootstrap credential and organization API keys stored as SHA-256 hashes. API keys are returned once. Use a high-entropy value, TLS, and secret storage. This is an early foundation: fine-grained key scopes, rotation endpoints, rate limiting, audit logging, and PostgreSQL integration security tests are not yet implemented.

