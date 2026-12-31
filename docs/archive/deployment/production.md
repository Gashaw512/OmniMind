# Production deployment direction

OmniMind does not yet ship a production deployment profile or claim production readiness. The current code can run an API and a separate PostgreSQL-backed ingestion worker, but the supplied filesystem object store, operational visibility, and deployment verification are not sufficient for a production guarantee.

Before a production deployment is evaluated, the operator must:

- Run migrations as the non-runtime migration owner and keep its credentials out of API/worker environments.
- Use restricted runtime, bootstrap, and worker roles with `NOBYPASSRLS` and verify tenant security against the deployed PostgreSQL version.
- Provide durable shared storage for originals. An S3-compatible adapter, object encryption, and orphan reconciliation are not included yet.
- Configure Redis availability, TLS, trusted ingress/proxy boundaries, connection limits, and rate-limit behavior.
- Set backups and prove restore for both PostgreSQL and uploaded files; database-only backup does not restore original documents.
- Add metrics/traces, alerting, worker backlog/retry monitoring, audit retention, and a credential rotation procedure.
- Integrate host user/group/resource authorization before using search for principals with different document entitlements. Current search has organization/workspace and API-key scope controls only.

See the [current self-hosted deployment guide](../../deployment/self-hosted.md) for the implemented process topology and configuration boundary. These are requirements and directions, not features that this repository currently provides.
