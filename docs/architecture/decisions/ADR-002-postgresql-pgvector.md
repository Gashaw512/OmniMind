# ADR-002: PostgreSQL and pgvector

- **Status:** Accepted
- **Decision:** PostgreSQL is the system of record; pgvector is available for the later retrieval milestone.
- **Reason:** relational constraints, transactions, full-text search, and vector operations can share one operational database initially.
- **Consequences:** vector dimensions and index compatibility require explicit modeling when embeddings are introduced. No vector implementation exists yet.

