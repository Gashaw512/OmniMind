# ADR-004: Provider-independent model gateway

- **Status:** Proposed
- **Decision:** future intelligence code will call internal generation and embedding interfaces implemented by provider adapters.
- **Reason:** tenant configuration must not couple business logic to one vendor.
- **Consequences:** adapters and capability negotiation will be designed when the grounded-answer vertical slice is implemented; there is no gateway code in the current milestone.

