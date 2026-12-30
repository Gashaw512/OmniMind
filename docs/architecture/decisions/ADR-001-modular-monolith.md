# ADR-001: Modular monolith

- **Status:** Accepted
- **Decision:** implement the API and domain packages in one deployable Python application with explicit internal boundaries.
- **Reason:** the first product risk is tenant-safe knowledge access, not service distribution. A modular monolith keeps local deployment and transactions simple while leaving extraction possible behind interfaces.
- **Consequences:** modules must avoid circular dependencies and HTTP concerns should stay in `apps/api`.

